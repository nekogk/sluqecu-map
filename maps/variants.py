"""
sluqecu_map.svg 에서 레이어를 골라 sluqecu_map04~07.svg 를 만든다.

사용법:
    python make_sluqecu_variants.py sluqecu_map.svg [출력폴더]

- 레이어 = <svg> 바로 아래의 <g id="..."> (Base, Landscape, Metro ...)
- 회색 처리: 해당 레이어 안에서 선(stroke)이 있는 요소에만 style="stroke:#BDBDBD" 를 넣음
  (inline style 이 .cls-* 클래스보다 우선하므로 원본 CSS 는 그대로 둠)
"""
import copy
import io
import re
import sys
from pathlib import Path
import xml.etree.ElementTree as ET

SVG_NS = "http://www.w3.org/2000/svg"
GREY = "#BDBDBD"

# ── 만들 파일 정의 ─────────────────────────────────────────────
# keep: 남길 레이어 (None 이면 전부), drop: 뺄 레이어, grey: 선을 회색으로 바꿀 레이어
VARIANTS = {
    "sluqecu_map04": dict(keep=None, drop={"Metro"}, grey=set()),
    "sluqecu_map05": dict(
        keep={"Track", "Railroad", "Highway", "Intersection",
              "Walk", "Path", "Sidewalk", "Landscape", "Base"},
        drop=set(),
        grey={"Track", "Railroad", "Highway", "Intersection"},
    ),
    "sluqecu_map06": dict(keep=None, drop={"Railroad"}, grey=set()),
    "sluqecu_map07": dict(
        keep={"Track", "Highway", "Intersection",
              "Metro", "Walk", "Path", "Sidewalk", "Landscape", "Base"},
        drop=set(),
        grey={"Track", "Highway", "Intersection"},
    ),
}


def register_namespaces(path):
    """원본의 xmlns 접두사를 그대로 쓰도록 등록 (ns0: 같은 접두사 방지)."""
    for _, (prefix, uri) in ET.iterparse(path, events=["start-ns"]):
        try:
            ET.register_namespace(prefix, uri)
        except ValueError:
            pass


def stroked_classes(root):
    """<style> 안 CSS 에서 stroke 를 지정하는(none 이 아닌) 클래스 이름 집합."""
    css = "".join(s.text or "" for s in root.iter(f"{{{SVG_NS}}}style"))
    result = set()
    for selectors, body in re.findall(r"([^{}]+)\{([^}]*)\}", css):
        m = re.search(r"(?<![-\w])stroke\s*:\s*([^;]+)", body)
        if m and m.group(1).strip() != "none":
            result.update(re.findall(r"\.([\w-]+)", selectors))
    return result


def has_stroke(el, stroked):
    if el.get("stroke") not in (None, "none"):
        return True
    m = re.search(r"(?<![-\w])stroke\s*:\s*([^;]+)", el.get("style", ""))
    if m:
        return m.group(1).strip() != "none"
    return any(c in stroked for c in el.get("class", "").split())


def set_stroke(el, color):
    style = re.sub(r"(?<![-\w])stroke\s*:\s*[^;]+;?", "", el.get("style", "")).strip()
    el.set("style", (style + ";" if style and not style.endswith(";") else style) + f"stroke:{color}")
    if el.get("stroke") is not None:
        el.set("stroke", color)


def build(src_root, spec, stroked):
    root = copy.deepcopy(src_root)
    layers = [c for c in root if c.tag == f"{{{SVG_NS}}}g" and c.get("id")]
    names = {c.get("id") for c in layers}

    for name in (spec["keep"] or set()) | spec["drop"] | spec["grey"]:
        if name not in names:
            print(f"  ⚠ 레이어 '{name}' 없음")

    for layer in layers:
        name = layer.get("id")
        if name in spec["drop"] or (spec["keep"] is not None and name not in spec["keep"]):
            root.remove(layer)
        elif name in spec["grey"]:
            n = 0
            for el in layer.iter():
                if has_stroke(el, stroked):
                    set_stroke(el, GREY)
                    n += 1
            print(f"  · {name}: 선 {n}개 → {GREY}")

    shown = [c.get("id") for c in root if c.tag == f"{{{SVG_NS}}}g" and c.get("id")]
    print(f"  표시 레이어 {len(shown)}개: {', '.join(shown)}")
    return root


def main():
    if len(sys.argv) < 2:
        sys.exit("사용법: python make_sluqecu_variants.py sluqecu_map.svg [출력폴더]")
    src = Path(sys.argv[1])
    out_dir = Path(sys.argv[2]) if len(sys.argv) > 2 else src.parent
    out_dir.mkdir(parents=True, exist_ok=True)

    register_namespaces(src)
    src_root = ET.parse(src).getroot()
    stroked = stroked_classes(src_root)

    for out_name, spec in VARIANTS.items():
        print(out_name)
        root = build(src_root, spec, stroked)
        buf = io.BytesIO()
        ET.ElementTree(root).write(buf, encoding="UTF-8", xml_declaration=True)
        (out_dir / f"{out_name}.svg").write_bytes(buf.getvalue())


if __name__ == "__main__":
    main()
