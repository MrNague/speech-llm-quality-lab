"""Convert the selected Service-Public guides into passages."""
import hashlib
import json
import sys
import zipfile
from pathlib import Path
from xml.etree import ElementTree

KNOWLEDGE = Path("knowledge")
MAX_WORDS = 200
DC = "{http://purl.org/dc/elements/1.1/}"
SECTIONS = {"Situation", "Chapitre", "SousChapitre", "Cas"}
SKIPPED = {"Titre", "TitreRiche", "ServiceEnLigne", "OuSAdresser", "Video"}


def raw_text(element):
    """Join the text in reading order, with spaces around paragraphs."""
    parts = [element.text or ""]
    for child in element:
        parts.append(raw_text(child))
        parts.append(child.tail or "")
    text = "".join(parts)
    return f" {text} " if element.tag in {"Paragraphe", "Item"} else text


def clean(element):
    """Return the text of an element, with normalized spaces."""
    return " ".join(raw_text(element).split())


def table_rows(table):
    """Yield each row as 'header : value' so that it makes sense alone."""
    header = []
    for row in table.iter("Rangée"):
        cells = [clean(cell) for cell in row.findall("Cellule")]
        if row.get("type") == "header":
            header = cells
        elif len(header) == len(cells):
            yield " ; ".join(f"{h} : {c}" if h else c for h, c in zip(header, cells))
        else:
            yield " ; ".join(cells)


def blocks(element, trail=()):
    """Yield (section, text) pairs in reading order."""
    for child in element:
        if child.tag in SKIPPED:
            continue
        if child.tag in {"Paragraphe", "Item"}:
            yield " > ".join(trail), clean(child)
        elif child.tag == "Tableau":
            for row in table_rows(child):
                yield " > ".join(trail), row
        else:
            title = child.find("Titre") if child.tag in SECTIONS else None
            name = clean(title) if title is not None else ""
            yield from blocks(child, trail + (name,) if name else trail)


def passages(root):
    """Group the blocks of one guide into passages of about MAX_WORDS words."""
    groups = []
    for tag in ("Introduction", "Texte", "ListeSituations"):
        for part in root.findall(tag):
            for section, text in blocks(part):
                if not text:
                    continue
                size = len(text.split())
                if groups and groups[-1][0] == section and groups[-1][2] + size <= MAX_WORDS:
                    groups[-1][1].append(text)
                    groups[-1][2] += size
                else:
                    groups.append([section, [text], size])
    doc_id = root.get("ID")
    for number, (section, texts, _) in enumerate(groups, start=1):
        yield {
            "schema_version": "1.0",
            "doc_id": doc_id,
            "doc_version": root.findtext(f"{DC}date").replace("modified ", ""),
            "passage_id": f"{doc_id}-{number:03d}",
            "language": "fr",
            "title": root.findtext(f"{DC}title").strip(),
            "section": section or "Introduction",
            "text": "\n".join(texts),
            "source_kind": "service_public",
            "source_url": root.get("spUrl"),
        }


def main(archive):
    source = json.loads((KNOWLEDGE / "source.json").read_text(encoding="utf-8"))
    selection = json.loads((KNOWLEDGE / "selection.json").read_text(encoding="utf-8"))
    if hashlib.sha256(Path(archive).read_bytes()).hexdigest() != source["sha256"]:
        raise SystemExit("This archive is not the one described in source.json.")
    count = 0
    with zipfile.ZipFile(archive) as files, open(
        KNOWLEDGE / "passages.jsonl", "w", encoding="utf-8", newline="\n"
    ) as output:
        for doc_id in (i for ids in selection.values() for i in ids):
            root = ElementTree.fromstring(files.read(f"{doc_id}.xml"))
            for passage in passages(root):
                output.write(json.dumps(passage, ensure_ascii=False) + "\n")
                count += 1
    print(f"{count} passages written")


if __name__ == "__main__":
    main(sys.argv[1])
