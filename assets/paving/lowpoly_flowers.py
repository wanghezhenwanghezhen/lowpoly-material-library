"""Build the three clean, two-colour base maps from analytical paint coverage."""
from pathlib import Path
import argparse

import numpy as np
from PIL import Image
from generate import Sample, flower


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="compare all shipped texels with the analytic source")
    args = parser.parse_args()
    destination = Path(__file__).resolve().parent / "motifs-lowpoly"
    base = np.array([164, 190, 192])
    accent = np.array([85, 108, 88])
    for key in ("flower_field", "flower_border", "flower_corner"):
        high_res = flower(Sample(768, 768, 0), key, coverage_only=True)[:, :, 0]
        coverage = high_res.reshape(192, 4, 192, 4).mean(axis=(1, 3))
        pixels = np.rint(base + (accent - base) * coverage[:, :, None]).astype(np.uint8)
        image_path = destination / (key + ".png")
        if args.check:
            with Image.open(image_path) as image:
                if not np.array_equal(np.asarray(image), pixels):
                    raise ValueError(f"Pixel mismatch in {image_path.name}")
        else:
            destination.mkdir(exist_ok=True)
            Image.fromarray(pixels).save(image_path)


if __name__ == "__main__":
    main()
