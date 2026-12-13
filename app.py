import argparse

import folium
import gradio as gr

from photo_detect.exif_reader import read_exif
from photo_detect.geocode import reverse_geocode
from photo_detect.credibility import photo_credibility, aggregate_credibility
from photo_detect.refine import refine_predictions
from photo_detect.result_cache import ResultCache
from photo_detect.antibot import verifier_debit, verifier_reponse, nouvelle_question

_geolocator = None
_analyzer = None
_ai_cache = ResultCache()

MAX_PHOTOS = 10


def get_geolocator():
    global _geolocator
    if _geolocator is None:
        from photo_detect.geolocator import Geolocator

        _geolocator = Geolocator()
    return _geolocator


def get_analyzer():
    global _analyzer
    if _analyzer is None:
        from photo_detect.content_analyzer import ContentAnalyzer

        _analyzer = ContentAnalyzer()
    return _analyzer


def build_map_html(points, title="Positions"):
    if not points:
        return ""
    location_map = folium.Map(
        location=[points[0]["lat"], points[0]["lon"]],
        zoom_start=6 if len(points) > 1 else 13,
        tiles="Esri WorldStreetMap",
        attr="Tiles © Esri",
    )
    for point in points:
        folium.Marker(
            [point["lat"], point["lon"]],
            popup=f"{point['label']} ({point['weight']} %)",
            tooltip=point["label"],
        ).add_to(location_map)
    return location_map._repr_html_()


def format_settings(settings):
    if not settings:
        return ""
    rows = []
    labels = {"iso": "ISO", "f_number": "Ouverture", "exposure": "Exposition", "focal_length": "Focale"}
    for key, label in labels.items():
        value = settings.get(key)
        if value:
            rows.append(f"**{label} :** {value}")
    return " · ".join(rows)


def _ai_results(image_path):
    cached = _ai_cache.get(image_path, "ai")
    if cached:
        return cached.get("predictions"), cached.get("content")

    predictions = get_geolocator().predict(image_path, top_k=15)
    content = None
    try:
        content = get_analyzer().analyze(image_path)
    except Exception:
        content = None

    _ai_cache.put(image_path, {"predictions": predictions, "content": content}, "ai")
    return predictions, content


def analyze_photo(image_path, use_ai=True):
    lines = [f"### 📷 `{image_path.split('/')[-1]}`", ""]
    position = None
    map_points = []

    exif = read_exif(image_path)

    if exif:
        if exif.get("date"):
            lines.append(f"📅 **Date :** `{exif['date']}`")
        if exif.get("camera"):
            lines.append(f"📷 **Appareil :** {exif['camera']}")
        extra = format_settings(exif.get("settings"))
        if extra:
            lines.append(f"⚙️ {extra}")

        if exif.get("gps"):
            lat, lon = exif["gps"]
            position = (lat, lon)
            lines.append(f"📍 **Position exacte (EXIF GPS) :** `{lat:.5f}, {lon:.5f}`")
            try:
                address = reverse_geocode(lat, lon)
                if address.get("summary"):
                    lines.append(f"🗺️ **Adresse :** {address['summary']}")
            except Exception as error:
                lines.append(f"🗺️ *Adresse indisponible ({error})*")
            map_points.append({"lat": lat, "lon": lon, "label": "EXIF GPS", "weight": 98})
            lines.append("")
            lines.append("**Confiance : 🟢 élevée** (coordonnées enregistrées par l'appareil)")
            return {
                "lines": lines,
                "position": position,
                "credibility": photo_credibility(exif),
                "map_points": map_points,
                "has_gps": True,
            }

    if not exif:
        lines.append("⚠️ **Aucune métadonnée EXIF** (typique d'une photo passée par WhatsApp, Instagram, Telegram ou un screenshot).")
        lines.append("")

    predictions = None
    content = None
    coherence = 0.0

    if use_ai:
        try:
            if predictions is None:
                predictions, content = _ai_results(image_path)
            if not predictions:
                raise RuntimeError("aucune prédiction")
            lines.append("## 🌍 Lieu estimé par l'IA (GeoCLIP + clustering)")
            lines.append("")
            lines.append("| # | Latitude | Longitude | Probabilité |")
            lines.append("|---|---|---|---|")
            for i, p in enumerate(predictions[:5], 1):
                lines.append(
                    f"| {i} | {p['latitude']:.3f} | {p['longitude']:.3f} | {p['confidence']*100:.2f} % |"
                )

            refinement = refine_predictions(predictions)
            best = {
                "latitude": refinement["latitude"],
                "longitude": refinement["longitude"],
                "confidence": predictions[0]["confidence"],
            }
            coherence = refinement["coherence"]
            lines.append("")
            lines.append(
                f"🧭 **Position retenue (centre de {refinement['n_members']} prédictions regroupées) :** "
                f"`{best['latitude']:.4f}, {best['longitude']:.4f}`"
            )
            lines.append(
                f"🧩 **Cohérence géographique : {coherence:.0%}** — "
                + ("les prédictions convergent vers la même zone (bon signe)" if coherence >= 0.7
                   else "les prédictions sont dispersées (lieu difficile à cerner)" if coherence >= 0.4
                   else "prédictions très dispersées : résultats peu fiables pour cette image")
            )
            position = (best["latitude"], best["longitude"])
            map_points.append({
                "lat": best["latitude"],
                "lon": best["longitude"],
                "label": "Position retenue",
                "weight": round(coherence * 100),
            })
            for p in predictions[:5]:
                map_points.append({
                    "lat": p["latitude"],
                    "lon": p["longitude"],
                    "label": f"Prédiction ({p['confidence']*100:.2f} %)",
                    "weight": round(p["confidence"] * 100, 2),
                })

            try:
                address = reverse_geocode(best["latitude"], best["longitude"])
                if address.get("summary"):
                    lines.append(f"🗺️ **Zone la plus probable :** {address['summary']}")
            except Exception:
                pass

            if content:
                lines.append("")
                lines.append("## 🏷️ Indices visuels (CLIP)")
                scene = ", ".join(label for label, _ in content["scene"])
                saison, score_saison = content["saison"]
                moment, score_moment = content["moment_journee"]
                lines.append(f"- **Scène :** {scene}")
                lines.append(f"- **Saison :** {saison} ({score_saison:.0%})")
                lines.append(f"- **Moment de la journée :** {moment} ({score_moment:.0%})")
            else:
                lines.append("\n*Analyse CLIP indisponible*")
        except Exception as error:
            lines.append(f"❌ **Erreur IA :** {error}")
    else:
        lines.append("ℹ️ *Analyse IA désactivée : coche « Utiliser l'IA » pour estimer le lieu depuis les pixels.*")

    if not exif or not exif.get("date"):
        lines.append("")
        lines.append("*💡 Sans métadonnées, la date reste inconnue : seuls les indices visuels (saison, ombres) donnent une idée de la période.*")

    return {
        "lines": lines,
        "position": position,
        "credibility": min(95.0, photo_credibility(exif, predictions, content) + coherence * 10),
        "map_points": map_points,
        "has_gps": False,
    }


def analyze(image_paths, use_ai=True):
    if not image_paths:
        return "📸 **Glisse une ou plusieurs photos pour commencer.**", ""

    paths = image_paths if isinstance(image_paths, list) else [image_paths]
    paths = paths[:MAX_PHOTOS]

    results = []
    for path in paths:
        results.append(analyze_photo(path, use_ai=use_ai))

    scores = [r["credibility"] for r in results]
    positions = [r["position"] for r in results if r["position"]]
    credibility, label = aggregate_credibility(scores, positions)

    summary = ["## 🧾 Verdict global", ""]
    summary.append(f"**Crédibilité de l'information : {credibility} / 100 → {label}**")
    summary.append("")
    summary.append("| Photo | Crédibilité | Source |")
    summary.append("|---|---|---|")
    for path, r in zip(paths, results):
        source = "EXIF GPS" if r["has_gps"] else "IA visuelle"
        summary.append(f"| `{path.split('/')[-1]}` | {r['credibility']} / 100 | {source} |")
    summary.append("")
    summary.append(
        "💡 *Plus tu fournis de photos prises au même endroit, plus le score monte : chaque photo concordante ajoute un bonus de cohérence. Des photos dispersées font baisser le verdict.*"
    )

    details = ["---", ""]
    for r in results:
        details.extend(r["lines"])
        details.append("")

    map_points = []
    for r in results:
        map_points.extend(r["map_points"])
    map_html = build_map_html(map_points)

    return "\n".join(summary + details), map_html


def analyze_securise(image_paths, use_ai, reponse, question, request: gr.Request = None):
    """Analyse protégée par l'anti-bot : limite d'utilisation + test humain.

    S'exécute AVANT chaque analyse. En cas d'échec, on renvoie un message clair
    et une NOUVELLE question (pour que le visiteur puisse réessayer).
    """
    # 1) Qui demande ? L'adresse IP du visiteur sert de clé pour le compteur.
    #    Si l'IP est inconnue (certains tunnels), tous partagent un même quota :
    #    plus restrictif mais toujours protégé.
    visiteur = "anonyme"
    if request is not None and getattr(request, "client", None) is not None:
        if request.client.host:
            visiteur = request.client.host

    autorise, message = verifier_debit(visiteur)
    if not autorise:
        q = nouvelle_question()
        return message, "", q, q["question"]

    # 2) Test humain : la réponse doit correspondre à la question affichée
    bonne = question.get("reponse", "") if isinstance(question, dict) else ""
    if not verifier_reponse(bonne, reponse or ""):
        q = nouvelle_question()
        return (
            "🤖 **Test anti-robot raté.** Réponds à la nouvelle question ci-dessous, "
            "puis relance l'analyse.",
            "",
            q,
            q["question"],
        )

    # 3) Tout est bon → analyse normale, puis on prépare une nouvelle question
    texte, carte = analyze(image_paths, use_ai=use_ai)
    q = nouvelle_question()
    return texte, carte, q, q["question"]


CUSTOM_CSS = """
.gradio-container {max-width: 1000px !important; margin: 0 auto !important;}
header {display: none !important;}
footer {display: none !important;}
#hero {text-align: center; padding: 8px 0 4px;}
#hero h1 {
    background: linear-gradient(90deg, #5b8cff, #8f6bff);
    -webkit-background-clip: text; background-clip: text; color: transparent;
}
#hero p {opacity: .75; font-size: 1rem;}
"""

GRADIO_MAJOR = int(gr.__version__.split(".")[0])


def build():
    blocks_kwargs = {"title": "Photo Detect IA"}
    if GRADIO_MAJOR < 6:
        blocks_kwargs["theme"] = gr.themes.Soft()
        blocks_kwargs["css"] = CUSTOM_CSS
    with gr.Blocks(**blocks_kwargs) as demo:
                q = nouvelle_question()
        state_question = gr.State(q)
        gr.Markdown(
            "# 📸 Photo Detect IA\n"
            "Glisse une ou plusieurs photos : je te dis **quand** elles ont été prises (EXIF) et **où**"
            " (GPS exact, ou estimation IA à partir des pixels), avec un **score de crédibilité**"
            " qui augmente quand plusieurs photos concordent.",
            elem_id="hero",
        )
        with gr.Row():
            with gr.Column(scale=1):
                images_input = gr.Files(
                    file_types=["image"],
                    label=f"Tes photos (jusqu'à {MAX_PHOTOS} — plusieurs = meilleure crédibilité)",
                )
                                analyze_btn = gr.Button("🔍 Analyser", variant="primary", size="lg")
            with gr.Column(scale=1):
                use_ai = gr.Checkbox(value=True, label="Utiliser l'IA si pas de GPS (plus lent au premier lancement)")
                analyze_btn = gr.Button("🔍 Analyser", variant="primary", size="lg")
            with gr.Column(scale=1):
                results = gr.Markdown("Les résultats apparaîtront ici.")
        with gr.Row():
            map_view = gr.HTML(label="Carte")
        gr.Markdown(
            "⚠️ *Utilisation responsable : vérification d'informations et analyse de tes propres photos."
            " Ne localise pas des personnes à leur insu.*",
        )
        analyze_btn.click(analyze, inputs=[images_input, use_ai], outputs=[results, map_view])
    return demo


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Interface Photo Detect IA")
    parser.add_argument("--share", action="store_true", help="lien public (utile sur Colab)")
    parser.add_argument("--port", type=int, default=7860)
    args = parser.parse_args()

    demo = build()
    launch_kwargs = {}
    if GRADIO_MAJOR >= 6:
        launch_kwargs["theme"] = gr.themes.Soft()
        launch_kwargs["css"] = CUSTOM_CSS
    demo.launch(share=args.share, server_port=args.port, **launch_kwargs)
