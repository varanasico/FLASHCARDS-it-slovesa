#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Generate flashcard sheet 1 matching FLASHCARDS-IT_front/back.pdf layout.

Reads sheet1_cards.json (or rebuilds it from SLOVESA-ČASY-PŘÍKLADY.pdf).
Outputs:
  FLASHCARDS-sheet1_front.pdf  - Italian side
  FLASHCARDS-sheet1_back.pdf   - Czech side (mirrored for duplex)
  FLASHCARDS-sheet1.pdf        - both pages
"""
from __future__ import annotations

import json
import re
from pathlib import Path

import fitz

ROOT = Path(__file__).resolve().parent
SRC_PDF = ROOT / "SLOVESA-ČASY-PŘÍKLADY.pdf"
CARDS_JSON = ROOT / "sheet1_cards.json"

PAGE_W = 617.953
PAGE_H = 864.567
HLINES = [11.338, 179.716, 348.095, 516.472, 684.851, 853.229]
VLINE = 308.976
COLS = 2
TITLE_SIZE = 27.3
BODY_SIZE = 11.0
TEXT_COLOR = (0x23 / 255, 0x22 / 255, 0x20 / 255)
LINE_COLOR = (0.1367, 0.1220, 0.1253)
PAD_LEFT = 28.338
PAD_RIGHT_COL = 162.901
TITLE_TOP = 30.288
BODY_TOP = 81.999
BODY_LINE = 13.2
FONT_REG = "/System/Library/Fonts/Supplemental/Arial.ttf"
FONT_BOLD = "/System/Library/Fonts/Supplemental/Arial Bold.ttf"

WANTED = [
    (0, "ESSERE", "BÝT"),
    (1, "AVERE", "MÍT"),
    (2, "FARE", "DĚLAT"),
    (3, "DIRE", "ŘÍKAT"),
    (4, "ANDARE", "JÍT / JET"),
    (5, "SAPERE", "VĚDĚT"),
    (6, "POTERE", "MOCI"),
    (7, "VOLERE", "CHTÍT"),
    (8, "VENIRE", "PŘIJÍT"),
    (9, "DOVERE", "MUSET"),
]

SHORTEN = {
    "Loro vanno in palestra tre volte a settimana.": "Loro vanno in palestra spesso.",
    "Chodí do posilovny třikrát týdně.": "Často chodí do posilovny.",
    "Loro sono andati al concerto ieri sera.": "Loro sono andati al concerto ieri.",
    "Dnes ráno jsem se dozvěděl tu zprávu.": "Dnes ráno jsem se dozvěděl zprávu.",
}


def parse_block(block: str):
    lines = [ln.strip() for ln in block.strip().splitlines() if ln.strip()]
    cleaned = []
    for ln in lines:
        if ln.startswith("Budoucí") or ln.startswith("Imperfetto") or ln == "￼":
            break
        if re.fullmatch(r"\d+", ln):
            break
        cleaned.append(ln)

    persons = {"io", "tu", "lui/lei", "noi", "voi", "loro"}
    i = 0
    pairs = []
    while i < len(cleaned) and len(pairs) < 6:
        if cleaned[i] not in persons:
            i += 1
            continue
        i += 1
        if i + 1 >= len(cleaned):
            break
        _form = cleaned[i]
        i += 1
        sentence = cleaned[i]
        i += 1
        if i >= len(cleaned):
            break
        translation = cleaned[i]
        i += 1
        while i < len(cleaned) and cleaned[i] not in persons:
            nxt = cleaned[i]
            has_cs = any(c in nxt for c in "áčďéěíňóřšťúůýžÁČĎÉĚÍŇÓŘŠŤÚŮÝŽ")
            has_cs_cur = any(c in translation for c in "áčďéěíňóřšťúůýžÁČĎÉĚÍŇÓŘŠŤÚŮÝŽ")
            if not has_cs_cur and has_cs:
                sentence = f"{sentence} {translation}"
                translation = nxt
                i += 1
                break
            if not has_cs_cur and not has_cs:
                sentence = f"{sentence} {nxt}"
                i += 1
                if i < len(cleaned):
                    translation = cleaned[i]
                    i += 1
                break
            break
        pairs.append((sentence, translation))
    return pairs


def parse_verb_page(text: str):
    parts = re.split(r"\nOsoba\nTvar\nVěta\nPřeklad\n", text)
    if len(parts) < 3:
        raise ValueError("Could not find presente/passato tables")
    return parse_block(parts[1]), parse_block(parts[2])


def rebuild_cards():
    src = fitz.open(SRC_PDF)
    cards = []
    for page_i, it_title, cs_title in WANTED:
        presente, passato = parse_verb_page(src[page_i].get_text())
        if len(presente) != 6 or len(passato) != 6:
            raise ValueError(f"{it_title}: expected 6+6 sentences")
        cards.append(
            {
                "it": it_title,
                "cs": cs_title,
                "it_pres": [SHORTEN.get(p[0], p[0]) for p in presente],
                "cs_pres": [SHORTEN.get(p[1], p[1]) for p in presente],
                "it_pass": [SHORTEN.get(p[0], p[0]) for p in passato],
                "cs_pass": [SHORTEN.get(p[1], p[1]) for p in passato],
            }
        )
    CARDS_JSON.write_text(json.dumps(cards, ensure_ascii=False, indent=2), encoding="utf-8")
    return cards


def load_cards():
    if CARDS_JSON.exists():
        return json.loads(CARDS_JSON.read_text(encoding="utf-8"))
    return rebuild_cards()


def draw_grid(page: fitz.Page) -> None:
    shape = page.new_shape()
    for y in HLINES:
        shape.draw_line(fitz.Point(0, y), fitz.Point(PAGE_W, y))
    shape.draw_line(fitz.Point(VLINE, 0), fitz.Point(VLINE, PAGE_H))
    shape.finish(color=LINE_COLOR, width=0.6)
    shape.commit()


def fit_text(text: str, fontsize: float, max_width: float, font: fitz.Font):
    size = fontsize
    while size >= 7.5:
        if font.text_length(text, fontsize=size) <= max_width:
            return text, size
        size -= 0.4
    t = text
    while len(t) > 4:
        t = t[:-1]
        cand = t.rstrip(" .,;:?!") + "…"
        if font.text_length(cand, fontsize=7.5) <= max_width:
            return cand, 7.5
    return text, 7.5


def draw_card(page, col, row, title, left_lines, right_lines, font_reg, font_bold):
    x0 = col * VLINE
    y0 = HLINES[row]
    page.insert_font(fontname="ArialBold", fontfile=FONT_BOLD)
    page.insert_font(fontname="ArialReg", fontfile=FONT_REG)

    tsize = TITLE_SIZE
    tw = font_bold.text_length(title, fontsize=tsize)
    while tw > VLINE - 16 and tsize > 16:
        tsize -= 0.5
        tw = font_bold.text_length(title, fontsize=tsize)
    title_x = x0 + (VLINE - tw) / 2
    title_y = y0 + (TITLE_TOP - HLINES[0]) + tsize * 0.78
    page.insert_text(
        fitz.Point(title_x, title_y),
        title,
        fontsize=tsize,
        fontname="ArialBold",
        color=TEXT_COLOR,
    )

    if col == 0:
        left_x = x0 + PAD_LEFT
        right_x = x0 + PAD_RIGHT_COL
    else:
        left_x = x0 + (323.1499 - VLINE)
        right_x = x0 + (453.3349 - VLINE)

    body_y0 = y0 + (BODY_TOP - HLINES[0])
    max_left = right_x - left_x - 3
    max_right = (x0 + VLINE - 6) - right_x

    for i, (lp, rp) in enumerate(zip(left_lines, right_lines)):
        y = body_y0 + i * BODY_LINE + BODY_SIZE * 0.78
        lt, ls = fit_text(lp, BODY_SIZE, max_left, font_reg)
        rt, rs = fit_text(rp, BODY_SIZE, max_right, font_reg)
        page.insert_text(fitz.Point(left_x, y), lt, fontsize=ls, fontname="ArialReg", color=TEXT_COLOR)
        page.insert_text(fitz.Point(right_x, y), rt, fontsize=rs, fontname="ArialReg", color=TEXT_COLOR)


def build_pdf(cards):
    font_reg = fitz.Font(fontfile=FONT_REG)
    font_bold = fitz.Font(fontfile=FONT_BOLD)

    front = fitz.open()
    fpage = front.new_page(width=PAGE_W, height=PAGE_H)
    draw_grid(fpage)
    for idx, card in enumerate(cards):
        draw_card(
            fpage,
            idx % COLS,
            idx // COLS,
            card["it"],
            card["it_pres"],
            card["it_pass"],
            font_reg,
            font_bold,
        )

    back = fitz.open()
    bpage = back.new_page(width=PAGE_W, height=PAGE_H)
    draw_grid(bpage)
    for idx, card in enumerate(cards):
        col = idx % COLS
        row = idx // COLS
        draw_card(
            bpage,
            1 - col,
            row,
            card["cs"],
            card["cs_pres"],
            card["cs_pass"],
            font_reg,
            font_bold,
        )

    front.save(ROOT / "FLASHCARDS-sheet1_front.pdf")
    back.save(ROOT / "FLASHCARDS-sheet1_back.pdf")
    both = fitz.open()
    both.insert_pdf(front)
    both.insert_pdf(back)
    both.save(ROOT / "FLASHCARDS-sheet1.pdf")
    for i, page in enumerate(both):
        page.get_pixmap(matrix=fitz.Matrix(1.6, 1.6)).save(ROOT / f"FLASHCARDS-sheet1_preview_p{i+1}.png")
    print("Created FLASHCARDS-sheet1_front.pdf / _back.pdf / .pdf")


def main():
    cards = load_cards()
    build_pdf(cards)


if __name__ == "__main__":
    main()
