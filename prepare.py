"""Build the pinned, text-only textbook corpus for the prerequisite comparison."""

import argparse
import hashlib
import json
import re
import urllib.request
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SOURCES = ROOT / ".sources"
CORPUS = ROOT / "corpus"
LICENSE = "https://creativecommons.org/licenses/by/4.0/"
REPOSITORIES = {
    "university-physics-bundle": (
        "650d22eea7eed6c35fc0408d8f3db621748165e0",
        [f"university-physics-volume-{n}" for n in range(1, 4)],
    ),
    "chemistry-bundle": ("975a49c31da3695a011455c975c53135438350d1", ["chemistry-2e"]),
}
PDF_ARCHIVE = "https://d3bxy9euw4e147.cloudfront.net/oscms-qa/media/documents/"
PDFS = {
    "calculus-volume-1": (PDF_ARCHIVE, "Calculus_Volume_1-OP.pdf"),
    "calculus-volume-2": (PDF_ARCHIVE, "Calculus_Volume_2-OP.pdf"),
    "calculus-volume-3": (PDF_ARCHIVE, "Calculus_Voume_3-LR.pdf"),
}
PDF_HASHES = {
    "calculus-volume-1": "8629c59d50a73661e91e5dbaa06adfec39af3589cbff49c7b9869e8e1a65088f",
    "calculus-volume-2": "04f3ca3a236b50e44aa6f8ff4b0aedfcb38365d6fc4bd533057acc78a388882d",
    "calculus-volume-3": "6b25739170ad05e0ba5d02d49d24f53e54db73c93f0af7336bb7654e69fb972a",
}
BLOCKS = {
    "caption", "definition", "entry", "equation", "example", "exercise", "item",
    "list", "meaning", "note", "para", "problem", "row", "solution", "term", "title",
    "commentary", "section", "figure", "table", "rule", "statement", "proof",
}
OMIT = {"image", "media", "video", "audio", "animation", "metadata", "object"}
MATH = {
    "mfrac": "({0})/({1})", "msup": "{0}^({1})", "msub": "{0}_({1})",
    "msubsup": "{0}_({1})^({2})", "msqrt": "sqrt({0})", "mroot": "root({1}, {0})",
    "munder": "{0}_({1})", "mover": "{0}^({1})", "munderover": "{0}_({1})^({2})",
    "menclose": "({0})", "mphantom": "", "mtr": "[{0}]", "mtable": "[{0}]",
}


def normalize(text):
    return " ".join(text.split())


def download(url, name):
    SOURCES.mkdir(exist_ok=True)
    dest = SOURCES / name
    if not dest.exists():
        temp = dest.with_suffix(".tmp")
        urllib.request.urlretrieve(url, temp)
        temp.replace(dest)
    return dest


def local(element):
    return element.tag.rsplit("}", 1)[-1]


def render_math(element):
    tag = local(element)
    children = [render_math(child) for child in element]
    if tag == "semantics":
        return children[0] if children else ""
    if tag in {"annotation", "annotation-xml"}:
        return ""
    raw = normalize(element.text or "")
    if not children:
        return raw
    if tag == "mfenced":
        return element.get("open", "(") + ", ".join(children) + element.get("close", ")")
    if tag in {"msqrt", "menclose", "mtr", "mtable"}:
        return MATH[tag].format(" ".join(children))
    if tag in MATH:
        return MATH[tag].format(*children)
    return " ".join(part for part in [raw, *children] if part)


def render(element):
    tag = local(element)
    if tag in OMIT:
        return ""
    if tag == "math":
        return render_math(element)
    if tag == "link" and not normalize("".join(element.itertext())):
        return ""
    text = (element.text or "") + "".join(
        render(child) + (child.tail or "") for child in element
    )
    if tag == "sup":
        return f"^({normalize(text)})"
    if tag == "sub":
        return f"_({normalize(text)})"
    if tag == "entry":
        return f" | {text}"
    if tag in BLOCKS:
        return f"\n{text}\n"
    return text


def prose(text):
    return "\n".join(line for line in map(normalize, text.splitlines()) if line)


def section(book, chapter_id, chapter, identifier, title, text):
    return {
        "id": f"{book}:{identifier}", "chapter_id": f"{book}:{chapter_id}",
        "chapter": chapter, "title": title, "text": text,
    }


def cnxml_sections(archive, prefix, book, collection):
    def walk(content, ancestors=()):
        for position, child in enumerate(content, 1):
            tag = local(child)
            if tag == "subcollection":
                title = child.findtext("{*}title")
                yield from walk(child.find("{*}content"), (*ancestors, (position, title)))
            if tag == "module":
                identifier = child.get("document")
                doc = ET.fromstring(archive.read(f"{prefix}modules/{identifier}/index.cnxml"))
                chapter_id = ".".join(str(part[0]) for part in ancestors) or "front-back"
                chapter = " / ".join(part[1] for part in ancestors) or "Front and back matter"
                yield section(
                    book, chapter_id, chapter, identifier, doc.findtext("{*}title"),
                    prose(render(doc.find("{*}content"))),
                )
    return list(walk(collection.find("{*}content")))


def source_metadata(book, title, url, license_text, attribution, **extra):
    return {
        "id": book, "title": title, "publisher": "OpenStax", "source": url,
        "book_url": f"https://openstax.org/details/books/{book}",
        "license": LICENSE, "license_notice": license_text,
        "attribution": attribution, **extra,
    }


def cnxml_books():
    for repo, (revision, books) in REPOSITORIES.items():
        repository = f"https://github.com/openstax/osbooks-{repo}"
        url = f"https://codeload.github.com/openstax/osbooks-{repo}/zip/{revision}"
        with zipfile.ZipFile(download(url, f"{repo}.zip")) as archive:
            prefix = archive.namelist()[0].split("/")[0] + "/"
            assert archive.read(prefix + "LICENSE").startswith(b"Attribution 4.0 International")
            for book in books:
                filename = f"collections/{book}.collection.xml"
                collection = ET.fromstring(archive.read(prefix + filename))
                license_node = collection.find("./{*}metadata/{*}license")
                assert license_node.get("url").replace("http:", "https:") == LICENSE
                title = collection.findtext("./{*}metadata/{*}title")
                data = cnxml_sections(archive, prefix, book, collection)
                attribution = f"Access for free at https://openstax.org/details/books/{book}"
                yield source_metadata(
                    book, title, f"{repository}/blob/{revision}/{filename}",
                    license_node.text, attribution, archive=url,
                ), data


def pdf_books():
    import pymupdf

    for book, (base, filename) in PDFS.items():
        path = download(base + filename, filename)
        with path.open("rb") as pdf:
            digest = hashlib.file_digest(pdf, "sha256").hexdigest()
        if digest != PDF_HASHES[book]:
            raise ValueError(f"Source PDF has changed: {filename}")
        with pymupdf.open(path) as doc:
            cover = prose("\n".join(page.get_text() for page in doc[:6]))
            notice = normalize(cover)
            if not re.search(r"Creative Commons Attribution 4\.0 International License", notice):
                raise ValueError(f"CC BY notice not found in {filename}")
            title = book.replace("-", " ").title()
            attribution = re.search(
                r"(?:Download|Access) for free at\s+(https?://\s*(?:openstax\.org|cnx\.org)/"
                r"[^”\"]+)[”\"]", notice, flags=re.I,
            )
            if not attribution:
                raise ValueError(f"Missing attribution line in {filename}")
            attribution_url = re.sub(r"-\s+", "", attribution[1]).replace(" ", "")
            toc = doc.get_toc(simple=False)
            starts = []
            for level, heading, page, dest in toc:
                if page > 0:
                    position = dest.get("to", pymupdf.Point(0, 0)).y
                    starts.append((level, normalize(heading), page, position))
            if not starts:
                raise ValueError(f"Missing section bookmarks in {filename}")
            result = []
            chapter = "Front matter"
            chapter_id = "front"
            for i, (level, heading, page, top) in enumerate(starts):
                if level == 1:
                    chapter = heading
                    chapter_id = f"b{i+1:03d}"
                _, _, end_page, bottom = starts[i + 1] if i + 1 < len(starts) else (0, "", len(doc) + 1, 0)
                passages = []
                for number in range(page, min(end_page + 1, len(doc) + 1)):
                    item = doc[number - 1]
                    y0 = max(0, top - 10) if number == page else 0
                    y1 = max(0, bottom - 10) if number == end_page else item.rect.height
                    if y0 >= y1:
                        continue
                    bounds = pymupdf.Rect(0, y0, item.rect.width, y1)
                    passages.append(item.get_text(clip=bounds))
                result.append(section(book, chapter_id, chapter, f"b{i+1:03d}", heading, prose("\n".join(passages))))
            yield source_metadata(
                book, title, base + filename, "Creative Commons Attribution 4.0 International License",
                f"Download for free at {attribution_url}",
                sha256=digest,
            ), result


def write_corpus(books):
    CORPUS.mkdir(exist_ok=True)
    for metadata, sections in books:
        path = CORPUS / f"{metadata['id']}.json"
        path.write_text(json.dumps({"book": metadata, "sections": sections}, ensure_ascii=False), encoding="utf-8")
        print(f"{path.name}: {len(sections)} sections, {sum(len(s['text']) for s in sections):,} characters")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--part", choices=["all", "cnxml", "pdf"], default="all")
    args = parser.parse_args()
    if args.part in {"all", "cnxml"}:
        write_corpus(cnxml_books())
    if args.part in {"all", "pdf"}:
        write_corpus(pdf_books())
