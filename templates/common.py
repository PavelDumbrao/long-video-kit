"""Общее для шаблонов: копирует GSAP и шрифты из templates/node_modules в проект и отдаёт CSS @font-face.
Перед первым запуском: cd templates && npm install"""
import os, shutil, sys

T = os.path.dirname(os.path.abspath(__file__))
NM = os.path.join(T, "node_modules")
FONTS = [("Onest", "onest", (400, 700, 800, 900)), ("Unbounded", "unbounded", (700, 900)), ("JetBrains Mono", "jetbrains-mono", (700,))]
HF_JSON = '{\n  "$schema": "https://hyperframes.heygen.com/schema/hyperframes.json",\n  "paths": {"blocks": "compositions", "components": "compositions/components", "assets": "assets"}\n}\n'


def prepare(proj):
    """Создаёт proj/assets с gsap.min.js и шрифтами, proj/hyperframes.json. Возвращает CSS со шрифтами."""
    if not os.path.isdir(NM):
        sys.exit("Нет templates/node_modules: выполни `cd templates && npm install`")
    A = os.path.join(proj, "assets"); os.makedirs(os.path.join(A, "fonts"), exist_ok=True)
    shutil.copy(os.path.join(NM, "gsap", "dist", "gsap.min.js"), A)
    css = []
    for fam, pkg, weights in FONTS:
        for wt in weights:
            for sub in ("cyrillic", "latin"):
                fn = f"{pkg}-{sub}-{wt}-normal.woff2"
                src = os.path.join(NM, "@fontsource", pkg, "files", fn)
                if os.path.exists(src):
                    shutil.copy(src, os.path.join(A, "fonts", fn))
                    css.append(f"@font-face{{font-family:'{fam}';font-weight:{wt};font-style:normal;font-display:block;src:url(assets/fonts/{fn}) format('woff2')}}")
    open(os.path.join(proj, "hyperframes.json"), "w").write(HF_JSON)
    return "\n".join(css)
