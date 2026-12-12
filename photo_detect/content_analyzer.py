import os

import torch
from PIL import Image
from transformers import CLIPProcessor, CLIPModel

os.environ.setdefault("OMP_NUM_THREADS", "4")
os.environ.setdefault("MKL_NUM_THREADS", "4")
torch.set_num_threads(min(4, os.cpu_count() or 4))

MAX_SIDE = 512


SCENES = [
    "une plage", "une montagne enneigee", "une foret", "un desert",
    "une ville avec des gratte-ciels", "une campagne agricole",
    "une interieur de maison", "une rue commerciale",
    "un monument historique", "une autoroute",
    "un lac", "une zone industrielle",
]

SEASONS = ["ete", "hiver", "printemps", "automne"]
DAYTIME = ["le matin", "midi", "l'apres-midi", "le soir au coucher du soleil", "la nuit"]


def _eco_image(image_path):
    """Réduit l'image avant analyse : moins de pixels décodés = moins d'énergie.

    CLIP redimensionne de toute façon en 224 px, donc au-delà de 512 px
    l'information utile est identique.
    """
    image = Image.open(image_path).convert("RGB")
    if max(image.size) > MAX_SIDE:
        image.thumbnail((MAX_SIDE, MAX_SIDE))
    return image


class ContentAnalyzer:
    def __init__(self, model_name="openai/clip-vit-base-patch32"):
        self.device = "cuda" if torch.cuda.is_available() else "cpu"
        self.model = CLIPModel.from_pretrained(model_name).to(self.device)
        self.processor = CLIPProcessor.from_pretrained(model_name)

        if self.device == "cpu":
            try:
                self.model = torch.ao.quantization.quantize_dynamic(
                    self.model, {torch.nn.Linear}, dtype=torch.qint8
                )
            except Exception:
                pass

    def _score(self, image, labels):
        inputs = self.processor(text=labels, images=image, return_tensors="pt", padding=True)
        inputs = {k: v.to(self.device) for k, v in inputs.items()}
        with torch.inference_mode():
            outputs = self.model(**inputs)
        probs = outputs.logits_per_image.softmax(dim=1)[0]
        ranked = sorted(zip(labels, probs.tolist()), key=lambda x: -x[1])
        return ranked

    def analyze(self, image_path):
        image = _eco_image(image_path)
        return {
            "scene": self._score(image, SCENES)[:3],
            "saison": self._score(image, SEASONS)[0],
            "moment_journee": self._score(image, DAYTIME)[0],
        }
