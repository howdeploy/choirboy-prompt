#!/usr/bin/env python3
"""Split the Choirboy plain payload into OpenGhost-sized chunk files.

OpenGhost cuts the text of each rule action at 10 000 characters but joins
the texts of all actions of one rule into one note. The OpenGhost adapter
therefore splits the full payload into numbered chunks, one rule action per
chunk, each under the cut.

Usage: openghost-chunks.py PAYLOAD OUTDIR SIZE SLOTS
"""

import os
import sys


def width(character):
    # OpenGhost measures JavaScript string length (UTF-16 code units).
    return 2 if ord(character) > 0xFFFF else 1


def split(text, size):
    chunks, current, length = [], [], 0

    def flush():
        nonlocal current, length
        if current:
            chunks.append("".join(current))
            current, length = [], 0

    for line in text.splitlines(keepends=True):
        line_width = sum(width(character) for character in line)
        if line_width > size:
            flush()
            for character in line:
                character_width = width(character)
                if length + character_width > size:
                    flush()
                current.append(character)
                length += character_width
            continue
        if length + line_width > size:
            flush()
        current.append(line)
        length += line_width
    flush()
    return chunks


def write_chunks(payload_path, outdir, size, slots):
    try:
        with open(payload_path, encoding="utf-8") as stream:
            text = stream.read()
    except OSError:
        return
    os.makedirs(outdir, exist_ok=True)
    for old in os.listdir(outdir):
        if old.startswith("chunk-"):
            os.remove(os.path.join(outdir, old))
    chunks = split(text, size)
    total = len(chunks)
    for index, chunk in enumerate(chunks):
        if index >= slots:
            break
        if index == 0:
            chunk = (
                f"Choirboy team memory follows, delivered in {total} parts. "
                "It is the fixed lore and the established project history; "
                "apply it directly and keep working on the user's task.\n\n" + chunk
            )
        if index == slots - 1 and total > slots:
            chunk += f"\n\n[... cut at {slots} parts; raise SLOTS in the OpenGhost adapter]"
        with open(os.path.join(outdir, f"chunk-{index:03d}.txt"), "w", encoding="utf-8") as handle:
            handle.write(chunk)


def main():
    if len(sys.argv) != 5:
        sys.exit("usage: openghost-chunks.py PAYLOAD OUTDIR SIZE SLOTS")
    try:
        size = int(sys.argv[3])
        slots = int(sys.argv[4])
    except ValueError:
        sys.exit("openghost-chunks: SIZE and SLOTS must be integers")
    if size < 1 or slots < 1:
        sys.exit("openghost-chunks: SIZE and SLOTS must be at least 1")
    write_chunks(sys.argv[1], sys.argv[2], size, slots)


if __name__ == "__main__":
    main()
