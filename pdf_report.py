"""pdf_report.py

Lib para gerar relatórios em PDF com FPDF + Altair (via vl_convert) + pandas.

Documentação completa (tutorial, exemplos, referência de parâmetros e coordenadas A4):
veja README.md na raiz do projeto.
"""

from __future__ import annotations

import math
from io import BytesIO
from typing import Any, Callable, Iterable, Literal, Mapping, Sequence, TypedDict

import altair as alt
import pandas as pd
import vl_convert as vlc
from fpdf import FPDF


def make_simple_page_template(
    *,
    header_left: str | None = None,
    header_right: str | None = None,
    footer_left: str | None = None,
    footer_right: str | None = None,
    draw_border: bool = False,
    show_page_number: bool = True,
    page_margin: float | None = None,
    min_margin_left: float = 12,
    min_margin_right: float = 12,
    min_margin_top: float = 22,
    min_margin_bottom: float = 18,
) -> Callable[["ReportBuilder"], None]:
    """Cria um template simples de página.

    - Escreve header/rodapé
    - Opcionalmente desenha uma borda
    - Opcionalmente mostra número da página
    """

    def _template(report: "ReportBuilder") -> None:
        pdf = report.pdf

        # Opcionalmente, permite que o template imponha/garanta margens.
        # Isso é útil para evitar conteúdo muito próximo às bordas e para
        # reservar espaço para header/rodapé.
        if page_margin is not None:
            m = float(page_margin)
            report.margin_left = max(report.margin_left, m)
            report.margin_right = max(report.margin_right, m)
            report.margin_top = max(report.margin_top, m)
            report.margin_bottom = max(report.margin_bottom, m)

        # Garante margens mínimas (evita conteúdo colado na borda).
        report.margin_left = max(report.margin_left, float(min_margin_left))
        report.margin_right = max(report.margin_right, float(min_margin_right))

        # E garante espaço mínimo para header/rodapé.
        report.margin_top = max(report.margin_top, float(min_margin_top))
        report.margin_bottom = max(report.margin_bottom, float(min_margin_bottom))

        x_left = report.margin_left
        x_right = report.page_w - report.margin_right

        # Posiciona header/linhas em função do topo útil (margin_top).
        # Ex.: com margin_top=22 => texto em y=14, linha em y=18.
        header_text_y = report.margin_top - 8
        header_line_y = report.margin_top - 4

        # Rodapé dentro da margem inferior.
        footer_text_y = report.page_h - report.margin_bottom + 6
        footer_line_y = report.page_h - report.margin_bottom + 2

        def text_right(xr: float, y: float, text: str) -> None:
            safe = report.safe_text(text)
            w = pdf.get_string_width(safe)
            pdf.text(xr - w, y, safe)

        pdf.set_text_color(60, 60, 60)

        if draw_border:
            pdf.set_draw_color(200, 200, 200)
            inset = min(report.margin_left, report.margin_right, report.margin_top, report.margin_bottom)
            pdf.rect(inset, inset, report.page_w - (2 * inset), report.page_h - (2 * inset))

        # Header (esquerda)
        pdf.set_font(report.font_family, "B", 11)
        if header_left:
            pdf.text(x_left, header_text_y, report.safe_text(header_left))

        # Header (direita): página e texto (sem offsets fixos)
        page_no_text = f"Pág. {pdf.page_no()}" if show_page_number else None
        if page_no_text:
            pdf.set_font(report.font_family, "", 9)
            page_no_w = pdf.get_string_width(page_no_text)
            text_right(x_right, header_text_y, page_no_text)
        else:
            page_no_w = 0.0

        if header_right:
            pdf.set_font(report.font_family, "B", 11)
            gap = 6.0 if page_no_w > 0 else 0.0
            text_right(x_right - page_no_w - gap, header_text_y, header_right)

        pdf.set_draw_color(220, 220, 220)
        pdf.line(x_left, header_line_y, x_right, header_line_y)

        # Footer
        pdf.set_draw_color(220, 220, 220)
        pdf.line(x_left, footer_line_y, x_right, footer_line_y)
        pdf.set_font(report.font_family, "", 9)
        if footer_left:
            pdf.text(x_left, footer_text_y, report.safe_text(footer_left))
        if footer_right:
            text_right(x_right, footer_text_y, footer_right)

    return _template


def _hex_to_rgb(hex_color: str) -> tuple[int, int, int]:
    value = hex_color.strip().lstrip("#")
    if len(value) != 6:
        raise ValueError("Cor hex inválida (use formato #RRGGBB)")
    r = int(value[0:2], 16)
    g = int(value[2:4], 16)
    b = int(value[4:6], 16)
    return r, g, b


def _coerce_rgb(color: tuple[int, int, int] | str | None) -> tuple[int, int, int] | None:
    """Aceita (R,G,B) ou "#RRGGBB" (ou None)."""

    if color is None:
        return None
    if isinstance(color, str):
        return _hex_to_rgb(color)
    return color


def format_brl(
    value: object,
    *,
    prefix: str = "R$",
    decimals: int = 2,
    thousands_sep: str = ".",
    decimal_sep: str = ",",
    show_sign: bool = False,
    negative_parens: bool = False,
    na: str = "-",
) -> str:
    """Formata números em BRL (pt-BR) sem dependências externas.

    Exemplos:
    - 1234.5 -> "R$ 1.234,50"
    - -10 -> "R$ -10,00" (ou "R$ (10,00)" com negative_parens=True)
    """

    if value is None:
        return na
    try:
        num = float(value)  # type: ignore[arg-type]
    except Exception:
        return _safe_text(str(value))

    sign = ""
    if num < 0:
        sign = "-" if not negative_parens else ""
    elif show_sign and num > 0:
        sign = "+"

    abs_num = abs(num)
    fmt = f"{{:,.{int(decimals)}f}}".format(abs_num)
    # Python usa "," para milhar e "." para decimal; troca para pt-BR.
    fmt = fmt.replace(",", "X").replace(".", decimal_sep).replace("X", thousands_sep)

    if negative_parens and num < 0:
        return f"{prefix} ({fmt})"
    return f"{prefix} {sign}{fmt}".strip()


def sign_arrow(
    value: object,
    *,
    up: str = "▲",
    down: str = "▼",
    flat: str = "◆",
    na: str = "",
    zero_is_flat: bool = True,
) -> str:
    """Retorna um indicador simples de direção (útil para variações de preço).

    Observação: por padrão usa símbolos Unicode (▲ ▼ ◆). Em fontes "core" do FPDF
    (Latin-1), isso pode virar '?' — para ficar bonito, use uma fonte Unicode (TTF)
    com `ReportBuilder(unicode_font_path=...)`. Se quiser forçar ASCII, passe
    `up="^"`, `down="v"`, `flat="-"`.
    """

    if value is None:
        return na
    try:
        num = float(value)  # type: ignore[arg-type]
    except Exception:
        return na

    if num > 0:
        return up
    if num < 0:
        return down
    return flat if zero_is_flat else na


def sign_text_color(
    value: object,
    *,
    negative: tuple[int, int, int] | str = "#D32F2F",
    positive: tuple[int, int, int] | str = "#2E7D32",
    neutral: tuple[int, int, int] | str = "#F9A825",
    na: tuple[int, int, int] | str | None = None,
    zero_is_neutral: bool = True,
) -> tuple[int, int, int] | None:
    """Mapeia valor numérico para cor (negativo/vermelho, positivo/verde, neutro/amarelo)."""

    if value is None:
        return _coerce_rgb(na)
    try:
        num = float(value)  # type: ignore[arg-type]
    except Exception:
        return _coerce_rgb(na)

    if num < 0:
        return _coerce_rgb(negative)
    if num > 0:
        return _coerce_rgb(positive)
    return _coerce_rgb(neutral) if zero_is_neutral else _coerce_rgb(na)


def format_change(
    value: object,
    *,
    kind: Literal["num", "pct", "brl"] = "num",
    symbol: bool = True,
    symbol_position: Literal["prefix", "suffix"] = "prefix",
    up: str = "▲",
    down: str = "▼",
    flat: str = "◆",
    decimals: int = 2,
    brl_prefix: str = "R$",
    pct_suffix: str = "%",
    na: str = "-",
) -> str:
    """Formata um valor com símbolo de direção + número/percentual/BRL.

    Exemplos (symbol_position="prefix"):
    - brl: "▲ R$ 1.234,56"
    - pct: "▼ -0,92%"
    - num: "◆ +0,00"

    Observação: se você não estiver usando uma fonte Unicode no PDF, os símbolos
    ▲▼◆ podem virar '?'. Nesse caso use uma fonte TTF via `unicode_font_path`.
    """

    if value is None:
        return na
    try:
        num = float(value)  # type: ignore[arg-type]
    except Exception:
        return str(value)

    sym = sign_arrow(num, up=up, down=down, flat=flat, na="")

    if kind == "brl":
        txt = format_brl(num, prefix=brl_prefix)
    elif kind == "pct":
        txt_num = f"{num:+.{int(decimals)}f}".replace(".", ",")
        txt = f"{txt_num}{pct_suffix}"
    else:
        txt = f"{num:+.{int(decimals)}f}".replace(".", ",")

    if not symbol or sym == "":
        return txt
    if symbol_position == "suffix":
        return f"{txt} {sym}"
    return f"{sym} {txt}"


def _safe_text(text: str) -> str:
    """Normaliza texto para evitar erro nas fontes padrão do FPDF (core fonts).

    Por padrão, esta lib usa fontes como "Helvetica", que suportam basicamente Latin-1.
    Alguns caracteres Unicode comuns (ex.: “—”, “…” e aspas curvas) podem gerar
    `FPDFUnicodeEncodingException`.

    Esta função troca os caracteres mais comuns por equivalentes ASCII e garante que
    o resultado seja codificável em Latin-1 (substituindo o resto por '?').
    """

    replacements: dict[str, str] = {
        "\u2014": "-",  # em dash —
        "\u2013": "-",  # en dash –
        "\u2212": "-",  # minus sign −
        "\u201c": '"',  # left double quote “
        "\u201d": '"',  # right double quote ”
        "\u2018": "'",  # left single quote ‘
        "\u2019": "'",  # right single quote ’
        "\u2026": "...",  # ellipsis …
        "\u00a0": " ",  # NBSP

        # Financeiro: mantém legibilidade em fontes core (Latin-1)
        "▲": "^",
        "▼": "v",
        "◆": "-",

        # Símbolos comuns no mercado financeiro (fallback ASCII para core fonts)
        "▲": "^",
        "▼": "v",
        "◆": "-",
    }

    out = text
    for src, dst in replacements.items():
        out = out.replace(src, dst)

    return out.encode("latin-1", errors="replace").decode("latin-1")


def _safe_text_unicode(text: str) -> str:
    """Normaliza texto preservando Unicode (para uso com fonte TTF Unicode)."""

    replacements: dict[str, str] = {
        "\u2014": "-",
        "\u2013": "-",
        "\u2212": "-",
        "\u201c": '"',
        "\u201d": '"',
        "\u2018": "'",
        "\u2019": "'",
        "\u2026": "...",
        "\u00a0": " ",
    }

    out = text
    for src, dst in replacements.items():
        out = out.replace(src, dst)
    return out


def make_top_bottom_bar_template(
    *,
    bar_hex: str = "#800000",
    bar_h: float = 6,
) -> Callable[["ReportBuilder"], None]:
    """Template que desenha uma barra colorida no topo e no rodapé.

    Ex.: barra vinho no topo e embaixo (padrão: #800000).
    """

    r, g, b = _hex_to_rgb(bar_hex)

    def _template(report: "ReportBuilder") -> None:
        pdf = report.pdf
        pdf.set_fill_color(r, g, b)
        # barra superior
        pdf.rect(0, 0, report.page_w, bar_h, style="F")
        # barra inferior
        pdf.rect(0, report.page_h - bar_h, report.page_w, bar_h, style="F")

    return _template


def normalize_pdf_bytes(pdf: FPDF) -> bytes:
    """Retorna bytes do PDF de forma consistente (fpdf pode devolver str)."""

    pdf_data = pdf.output(dest="S")
    if isinstance(pdf_data, str):
        return pdf_data.encode("latin1")
    return bytes(pdf_data)


def png_size_px(png_bytes: bytes) -> tuple[int, int]:
    """Lê width/height do IHDR do PNG sem dependências externas."""

    if len(png_bytes) < 24:
        raise ValueError("PNG inválido: muito pequeno")
    if png_bytes[:8] != b"\x89PNG\r\n\x1a\n":
        raise ValueError("PNG inválido: assinatura incorreta")
    if png_bytes[12:16] != b"IHDR":
        raise ValueError("PNG inválido: chunk IHDR não encontrado")
    w_px = int.from_bytes(png_bytes[16:20], "big")
    h_px = int.from_bytes(png_bytes[20:24], "big")
    if w_px <= 0 or h_px <= 0:
        raise ValueError("PNG inválido: dimensões inválidas")
    return w_px, h_px


def _mm_to_px(mm: float, dpi: int) -> float:
    return (mm / 25.4) * float(dpi)


def _infer_chart_base_size_px(chart: alt.Chart) -> tuple[int, int]:
    """Tenta inferir width/height do spec Vega-Lite (em px).

    Se não existir, usa defaults razoáveis.
    """

    default_w = 200
    default_h = 200
    try:
        spec = chart.to_dict()
    except Exception:
        return default_w, default_h

    w = spec.get("width")
    h = spec.get("height")

    w_px = int(w) if isinstance(w, int) and w > 0 else default_w
    h_px = int(h) if isinstance(h, int) and h > 0 else default_h
    return w_px, h_px


class ReportBuilder:
    """Builder de PDF com cursor/paginação e opção de posicionamento absoluto."""

    def __init__(
        self,
        *,
        orientation: str = "P",
        unit: str = "mm",
        format: str = "A4",
        font_family: str = "Helvetica",
        unicode_font_path: str | None = None,
        unicode_font_family: str = "Unicode",
        margin_left: float = 12,
        margin_right: float = 12,
        margin_top: float = 12,
        margin_bottom: float = 12,
        default_text_color: tuple[int, int, int] | str = (0, 0, 0),
        auto_page_break: bool = False,
        page_template: Callable[["ReportBuilder"], None] | None = None,
    ) -> None:
        self.pdf = FPDF(orientation=orientation, unit=unit, format=format)
        self.pdf.set_auto_page_break(auto_page_break, margin=margin_bottom)

        self._allow_unicode = bool(unicode_font_path)
        if unicode_font_path:
            # fpdf2: fonte TrueType com suporte a Unicode
            self.pdf.add_font(unicode_font_family, "", unicode_font_path)
            self.pdf.add_font(unicode_font_family, "B", unicode_font_path)
            self._font_family = unicode_font_family
        else:
            self._font_family = str(font_family)

        self.margin_left = float(margin_left)
        self.margin_right = float(margin_right)
        self.margin_top = float(margin_top)
        self.margin_bottom = float(margin_bottom)

        coerced = _coerce_rgb(default_text_color)
        self._default_text_color: tuple[int, int, int] = coerced if coerced is not None else (0, 0, 0)

        # Template (opcional) executado toda vez que uma página é criada.
        # Use isso para desenhar cabeçalho/rodapé/bordas/logo/marca d'água.
        # Importante: o template deve, preferencialmente, apenas DESENHAR (não depender do cursor).
        self._page_template = page_template

        self._new_page()

    @property
    def font_family(self) -> str:
        return self._font_family

    def safe_text(self, text: str) -> str:
        return _safe_text_unicode(text) if self._allow_unicode else _safe_text(text)

    def set_default_text_color(self, color: tuple[int, int, int] | str) -> None:
        coerced = _coerce_rgb(color)
        if coerced is None:
            raise ValueError("Cor inválida para set_default_text_color")
        self._default_text_color = coerced
        self.pdf.set_text_color(*self._default_text_color)

    def set_page_template(self, template: Callable[["ReportBuilder"], None] | None) -> None:
        """Define/atualiza o template para as próximas páginas.

        Para aplicar o template na página atual, chame `template(report)` manualmente.
        """

        self._page_template = template

    def _new_page(self) -> None:
        """Cria uma nova página, aplica o template e reseta o cursor."""

        self.pdf.add_page()
        if self._page_template is not None:
            self._page_template(self)
        # Garante que o conteúdo comece na cor padrão (o template pode ter alterado).
        self.pdf.set_text_color(*self._default_text_color)
        self._cursor_x = self.margin_left
        self._cursor_y = self.margin_top

    def add_page(self) -> None:
        """API pública: adiciona uma página aplicando o template."""

        self._new_page()

    @property
    def page_w(self) -> float:
        return float(self.pdf.w)

    @property
    def page_h(self) -> float:
        return float(self.pdf.h)

    @property
    def content_w(self) -> float:
        return self.page_w - self.margin_left - self.margin_right

    @property
    def y(self) -> float:
        return self._cursor_y

    def _ensure_space(self, needed_h: float) -> None:
        usable_bottom = self.page_h - self.margin_bottom
        if self._cursor_y + needed_h <= usable_bottom:
            return
        self._new_page()

    def spacer(self, h: float = 4) -> None:
        """Avança o cursor verticalmente."""

        self._ensure_space(h)
        self._cursor_y += h

    def set_cursor(self, *, x: float | None = None, y: float | None = None) -> None:
        """Define o ponto de escrita do modo fluxo."""

        if x is not None:
            self._cursor_x = x
        if y is not None:
            self._cursor_y = y

    def heading(
        self,
        text: str,
        *,
        level: int = 1,
        x: float | None = None,
        y: float | None = None,
        w: float | None = None,
        text_color: tuple[int, int, int] | str | None = None,
        bold: bool | None = None,
        advance_cursor: bool = True,
    ) -> None:
        """Escreve um título.

        - x/y/w controlam posição e largura.
        - advance_cursor=True: escreve no cursor e atualiza cursor.
        - advance_cursor=False: escreve em coordenadas fixas sem afetar o fluxo.
        """

        if level <= 1:
            font_size = 16
            style = "B"
            line_h = 9
        elif level == 2:
            font_size = 13
            style = "B"
            line_h = 7
        else:
            font_size = 11
            style = "B"
            line_h = 6

        if bold is not None:
            style = "B" if bold else ""

        draw_x = self.margin_left if x is None else x
        draw_w = self.content_w if w is None else w

        coerced_color = _coerce_rgb(text_color) if text_color is not None else None
        if coerced_color is not None:
            self.pdf.set_text_color(*coerced_color)
        else:
            self.pdf.set_text_color(*self._default_text_color)

        if advance_cursor and y is not None:
            self._cursor_y = max(self._cursor_y, y)
        draw_y = self._cursor_y if y is None or advance_cursor else y

        if advance_cursor:
            self._ensure_space(line_h + 2)
            draw_y = self._cursor_y
        else:
            usable_bottom = self.page_h - self.margin_bottom
            if draw_y + (line_h + 2) > usable_bottom:
                self._new_page()
                draw_y = self.margin_top if y is None else y

        self.pdf.set_xy(draw_x, draw_y)
        self.pdf.set_font(self._font_family, style, font_size)
        self.pdf.multi_cell(draw_w, line_h, self.safe_text(text))
        if advance_cursor:
            self._cursor_y = self.pdf.get_y() + 2

        # Evita "vazar" cor para os próximos blocos.
        if coerced_color is not None:
            self.pdf.set_text_color(*self._default_text_color)

    def paragraph(
        self,
        text: str,
        *,
        x: float | None = None,
        y: float | None = None,
        w: float | None = None,
        font_size: int = 11,
        line_h: float = 6,
        text_color: tuple[int, int, int] | str | None = None,
        bold: bool = False,
        advance_cursor: bool = True,
    ) -> None:
        """Escreve um parágrafo com quebra de linha (wrap)."""

        approx_lines = max(1, int(len(text) / 95) + 1)
        needed_h = approx_lines * line_h + 2

        draw_x = self.margin_left if x is None else x
        draw_w = self.content_w if w is None else w

        coerced_color = _coerce_rgb(text_color) if text_color is not None else None
        if coerced_color is not None:
            self.pdf.set_text_color(*coerced_color)
        else:
            self.pdf.set_text_color(*self._default_text_color)

        if advance_cursor and y is not None:
            self._cursor_y = max(self._cursor_y, y)
        draw_y = self._cursor_y if y is None or advance_cursor else y

        if advance_cursor:
            self._ensure_space(needed_h)
            draw_y = self._cursor_y
        else:
            usable_bottom = self.page_h - self.margin_bottom
            if draw_y + needed_h > usable_bottom:
                self._new_page()
                draw_y = self.margin_top if y is None else y

        self.pdf.set_xy(draw_x, draw_y)
        self.pdf.set_font(self._font_family, "B" if bold else "", font_size)
        self.pdf.multi_cell(draw_w, line_h, self.safe_text(text))
        if advance_cursor:
            self._cursor_y = self.pdf.get_y() + 2

        if coerced_color is not None:
            self.pdf.set_text_color(*self._default_text_color)

    def chart(
        self,
        chart: alt.Chart,
        *,
        title: str | None = None,
        x: float | None = None,
        y: float | None = None,
        w: float | None = None,
        h: float | None = None,
        scale: int = 3,
        min_dpi: int = 220,
        max_scale: int = 8,
        preserve_aspect: bool = True,
        pdf_style: bool = True,
        advance_cursor: bool = True,
    ) -> None:
        """Insere um gráfico Altair no PDF."""

        if title:
            self.heading(title, level=3)

        draw_x = self.margin_left if x is None else x
        if advance_cursor and y is not None:
            self._cursor_y = max(self._cursor_y, y)
        draw_y = self._cursor_y if y is None or advance_cursor else y

        target_w = self.content_w if w is None else float(w)

        # Estilo para PDF: aumenta tamanhos de fonte para ficar legível no papel.
        # (Você pode desligar passando pdf_style=False.)
        chart_to_render = chart
        if pdf_style:
            chart_to_render = (
                # Fundo branco: evita transparência no PNG (melhor para PDF/impressão).
                chart_to_render.properties(background="white")
                .configure_view(fill="white")
                .configure_axis(labelFontSize=11, titleFontSize=12)
                .configure_legend(labelFontSize=11, titleFontSize=12)
                .configure_title(fontSize=14)
            )

        # Aspect ratio: se w/h forem passados, por padrão a gente NÃO distorce.
        base_w_px, base_h_px = _infer_chart_base_size_px(chart_to_render)
        aspect = float(base_h_px) / float(base_w_px) if base_w_px > 0 else 1.0

        if h is None:
            target_h = target_w * aspect
        else:
            box_h = float(h)
            if preserve_aspect:
                # Mantém a proporção dentro da caixa (target_w x box_h).
                natural_h = target_w * aspect
                if natural_h <= box_h:
                    target_h = natural_h
                else:
                    target_h = box_h
                    target_w = box_h / aspect if aspect > 0 else target_w
            else:
                # Permite distorcer (não recomendado)
                target_h = box_h

        # Qualidade: tenta garantir um DPI mínimo no tamanho final do PDF.
        desired_w_px = _mm_to_px(target_w, int(min_dpi))
        desired_h_px = _mm_to_px(target_h, int(min_dpi))
        auto_scale_w = math.ceil(desired_w_px / max(1, base_w_px))
        auto_scale_h = math.ceil(desired_h_px / max(1, base_h_px))
        auto_scale = max(auto_scale_w, auto_scale_h)

        effective_scale = int(max(1, scale, auto_scale))
        effective_scale = int(min(effective_scale, max_scale))

        png_data = vlc.vegalite_to_png(chart_to_render.to_json(), scale=effective_scale)

        if advance_cursor:
            self._ensure_space(target_h + 2)
            draw_y = self._cursor_y
        else:
            usable_bottom = self.page_h - self.margin_bottom
            if draw_y + target_h > usable_bottom:
                self._new_page()
                draw_y = self.margin_top if y is None else y

        img_stream = BytesIO(png_data)
        self.pdf.image(img_stream, x=draw_x, y=draw_y, w=target_w, h=target_h)
        if advance_cursor:
            self._cursor_y = draw_y + target_h + 2

    def table(
        self,
        df: pd.DataFrame,
        *,
        title: str | None = None,
        x: float | None = None,
        y: float | None = None,
        w: float | None = None,
        h: float | None = None,
        row_h: float = 8,
        col_widths: Sequence[float] | None = None,
        header_fill: tuple[int, int, int] = (31, 119, 180),
        header_text: tuple[int, int, int] = (255, 255, 255),
        body_fill: tuple[int, int, int] | None = None,
        body_text: tuple[int, int, int] = (0, 0, 0),
        value_formatters: Mapping[str, Callable[[object], str]] | None = None,
        value_text_colors: Mapping[str, Callable[[object], tuple[int, int, int] | str | None]] | None = None,
        cell_text_color: Callable[[str, object], tuple[int, int, int] | str | None] | None = None,
        border: int = 1,
        align: str = "C",
        font_family: str | None = None,
        font_size: int = 10,
        advance_cursor: bool = True,
    ) -> None:
        """Desenha um DataFrame como tabela.

        - x/y/w/h controlam a região:
          - x/y: canto superior esquerdo
          - w: largura total
          - h: altura máxima da área (quando atingir, quebra de página e continua)
        """

        if df is None or df.empty:
            return
        if title:
            self.heading(title, level=3)

        font_family = self._font_family if font_family is None else str(font_family)

        draw_x = self.margin_left if x is None else x
        if advance_cursor and y is not None:
            self._cursor_y = max(self._cursor_y, y)
        draw_y_start = self._cursor_y if y is None or advance_cursor else y

        def region_bottom(y_start: float) -> float:
            page_bottom = self.page_h - self.margin_bottom
            if h is None:
                return page_bottom
            return min(page_bottom, y_start + h)

        table_w = self.content_w if w is None else float(w)

        def _format_cell(col: str, v: object) -> str:
            fmt = value_formatters.get(col) if value_formatters is not None else None
            if fmt is None:
                return str(v)
            try:
                return fmt(v)
            except Exception:
                return str(v)

        if col_widths is None:
            # Auto-fit: mede header + conteúdo (até um limite) e normaliza para caber em table_w.
            padding_mm = 1.6
            min_col_w = 12.0
            max_rows_scan = 200

            raw: list[float] = []
            cols = [str(c) for c in df.columns]

            # Header (bold)
            self.pdf.set_font(font_family, "B", font_size)
            for col in cols:
                raw.append(self.pdf.get_string_width(self.safe_text(col)) + (2 * padding_mm))

            # Body (regular)
            self.pdf.set_font(font_family, "", font_size)
            scan_n = min(int(len(df)), max_rows_scan)
            if scan_n > 0:
                head_df = df.head(scan_n)
                for idx, col in enumerate(cols):
                    max_w = raw[idx]
                    for v in head_df[col].tolist():
                        s = _format_cell(col, v)
                        max_w = max(max_w, self.pdf.get_string_width(self.safe_text(s)) + (2 * padding_mm))
                    raw[idx] = max_w

            # Aplica mínimo
            raw = [max(min_col_w, wv) for wv in raw]

            # Normaliza para caber em table_w.
            total = sum(raw) if raw else 1.0
            if total <= 0:
                total = 1.0

            widths = list(raw)
            if total <= table_w:
                # Sobra espaço: mantém fit e joga o restante na última coluna.
                widths[-1] += (table_w - total)
            else:
                # Falta espaço: encolhe apenas o necessário, respeitando min_col_w.
                overflow = total - table_w
                shrinkables = [max(0.0, wv - min_col_w) for wv in widths]
                shrink_total = sum(shrinkables)
                if shrink_total <= 0:
                    widths = [min_col_w] * len(widths)
                elif overflow >= shrink_total:
                    widths = [min_col_w] * len(widths)
                else:
                    for i in range(len(widths)):
                        if shrinkables[i] <= 0:
                            continue
                        take = overflow * (shrinkables[i] / shrink_total)
                        widths[i] = max(min_col_w, widths[i] - take)

                    # Ajuste fino para somar exatamente table_w (compensa arredondamento)
                    diff = sum(widths) - table_w
                    if abs(diff) > 1e-6:
                        # aplica na última coluna que ainda tem folga acima do mínimo
                        for i in range(len(widths) - 1, -1, -1):
                            if widths[i] > min_col_w or diff < 0:
                                widths[i] -= diff
                                if widths[i] < min_col_w:
                                    widths[i] = min_col_w
                                break

            # Reforça mínimo após normalização (pode acontecer quando table_w é pequeno)
            # Se estourar, mantém mínimo e reescala o resto.
            below = [i for i, wv in enumerate(widths) if wv < min_col_w]
            if below:
                fixed = len(below) * min_col_w
                remaining = table_w - fixed
                if remaining <= 0:
                    widths = [min_col_w] * len(widths)
                else:
                    free_idx = [i for i in range(len(widths)) if i not in below]
                    free_raw_total = sum(raw[i] for i in free_idx) or 1.0
                    for i in range(len(widths)):
                        if i in below:
                            widths[i] = min_col_w
                        else:
                            widths[i] = raw[i] * (remaining / free_raw_total)

            col_widths = widths
        else:
            if len(col_widths) != len(df.columns):
                raise ValueError("col_widths precisa ter o mesmo tamanho de df.columns")

        def draw_header() -> None:
            self.pdf.set_fill_color(*header_fill)
            self.pdf.set_text_color(*header_text)
            self.pdf.set_font(font_family, "B", font_size)
            x_pos = draw_x
            y_pos = self._cursor_y
            for value, cell_w in zip(df.columns, col_widths, strict=False):
                self.pdf.set_xy(x_pos, y_pos)
                self.pdf.cell(cell_w, row_h, txt=self.safe_text(str(value)), border=border, ln=0, align=align, fill=True)
                x_pos += cell_w
            self._cursor_y += row_h

        def draw_row(row_values: Iterable[object]) -> None:
            if body_fill is not None:
                self.pdf.set_fill_color(*body_fill)
                fill = True
            else:
                fill = False
            self.pdf.set_font(font_family, "", font_size)
            x_pos = draw_x
            y_pos = self._cursor_y
            for col_name, value, cell_w in zip(df.columns, row_values, col_widths, strict=False):
                self.pdf.set_xy(x_pos, y_pos)

                # Texto formatado por coluna (ex.: BRL)
                txt: str
                fmt = value_formatters.get(str(col_name)) if value_formatters is not None else None
                if fmt is not None:
                    try:
                        txt = fmt(value)
                    except Exception:
                        txt = str(value)
                else:
                    txt = str(value)

                # Cor por célula/coluna (ex.: negativo vermelho, positivo verde)
                chosen = None
                if cell_text_color is not None:
                    chosen = cell_text_color(str(col_name), value)
                elif value_text_colors is not None:
                    fn = value_text_colors.get(str(col_name))
                    if fn is not None:
                        chosen = fn(value)

                coerced = _coerce_rgb(chosen) if chosen is not None else None
                self.pdf.set_text_color(*(coerced if coerced is not None else body_text))

                self.pdf.cell(cell_w, row_h, txt=self.safe_text(txt), border=border, ln=0, align=align, fill=fill)
                x_pos += cell_w
            self._cursor_y += row_h

            # volta para cor padrão da tabela
            self.pdf.set_text_color(*body_text)

        self._cursor_y = draw_y_start

        # header + 1 linha mínima
        if advance_cursor:
            self._ensure_space(row_h * 2)
            if self._cursor_y + (row_h * 2) > region_bottom(self._cursor_y):
                self._new_page()
                self._cursor_y = self.margin_top if y is None else y
        else:
            if self._cursor_y + (row_h * 2) > region_bottom(self._cursor_y):
                self._new_page()
                self._cursor_y = self.margin_top if y is None else y

        draw_header()

        for _, row in df.iterrows():
            if advance_cursor:
                old_page = self.pdf.page_no()
                self._ensure_space(row_h)
                if self._cursor_y + row_h > region_bottom(self._cursor_y):
                    self._new_page()
                    self._cursor_y = self.margin_top if y is None else y
                if self.pdf.page_no() != old_page:
                    draw_header()
            else:
                if self._cursor_y + row_h > region_bottom(self._cursor_y):
                    self._new_page()
                    self._cursor_y = self.margin_top if y is None else y
                    draw_header()

            draw_row(row.values.tolist())

        if advance_cursor:
            self.spacer(2)

    def bytes(self) -> bytes:
        return normalize_pdf_bytes(self.pdf)


class ReportItem(TypedDict, total=False):
    """Representa um bloco do relatório.

    A ideia é: seus gráficos e tabelas já existem no sistema.
    Você apenas monta uma lista de itens (com parâmetros) e manda renderizar.

    Campos comuns:
    - kind: tipo do item
    - x/y/w/h/advance_cursor: posicionamento e tamanho

    Tipos suportados (kind):
    - "heading": usa ReportBuilder.heading
    - "paragraph": usa ReportBuilder.paragraph
    - "chart": usa ReportBuilder.chart (precisa do campo chart)
    - "table": usa ReportBuilder.table (precisa do campo df)
    - "spacer": usa ReportBuilder.spacer (precisa do campo h)
    - "page": quebra de página (usa ReportBuilder.add_page)
    """

    kind: Literal["heading", "paragraph", "chart", "table", "spacer", "page"]

    # heading / paragraph
    text: str
    level: int
    font_size: int
    line_h: float
    text_color: tuple[int, int, int] | str
    bold: bool

    # chart
    chart: alt.Chart
    title: str
    scale: int
    min_dpi: int
    max_scale: int
    preserve_aspect: bool
    pdf_style: bool

    # table
    df: pd.DataFrame
    row_h: float
    col_widths: Sequence[float]
    header_fill: tuple[int, int, int] | str
    header_text: tuple[int, int, int] | str
    body_fill: tuple[int, int, int] | str
    body_text: tuple[int, int, int] | str
    value_formatters: Mapping[str, Callable[[object], str]]
    value_text_colors: Mapping[str, Callable[[object], tuple[int, int, int] | str | None]]
    cell_text_color: Callable[[str, object], tuple[int, int, int] | str | None]
    border: int
    align: str
    font_family: str
    table_font_size: int

    # shared layout
    x: float
    y: float
    w: float
    h: float
    advance_cursor: bool


def render_items(report: ReportBuilder, items: Sequence[ReportItem]) -> None:
    """Renderiza uma lista de itens no PDF.

    Use isso quando os dados/gráficos já existem e você só quer posicionar.
    """

    for item in items:
        kind = item.get("kind")
        if kind == "page":
            report.add_page()
            continue
        if kind == "spacer":
            report.spacer(float(item.get("h", 4)))
            continue

        # Layout default
        x = item.get("x")
        y = item.get("y")
        w = item.get("w")
        h = item.get("h")
        advance_cursor = bool(item.get("advance_cursor", True))

        if kind == "heading":
            report.heading(
                item.get("text", ""),
                level=int(item.get("level", 1)),
                x=x,
                y=y,
                w=w,
                text_color=item.get("text_color"),
                bold=item.get("bold"),
                advance_cursor=advance_cursor,
            )
        elif kind == "paragraph":
            report.paragraph(
                item.get("text", ""),
                x=x,
                y=y,
                w=w,
                font_size=int(item.get("font_size", 11)),
                line_h=float(item.get("line_h", 6)),
                text_color=item.get("text_color"),
                bold=bool(item.get("bold", False)),
                advance_cursor=advance_cursor,
            )
        elif kind == "chart":
            report.chart(
                item["chart"],
                title=item.get("title"),
                x=x,
                y=y,
                w=w,
                h=h,
                scale=int(item.get("scale", 3)),
                min_dpi=int(item.get("min_dpi", 220)),
                max_scale=int(item.get("max_scale", 8)),
                preserve_aspect=bool(item.get("preserve_aspect", True)),
                pdf_style=bool(item.get("pdf_style", True)),
                advance_cursor=advance_cursor,
            )
        elif kind == "table":
            header_fill = _coerce_rgb(item.get("header_fill"))
            header_text = _coerce_rgb(item.get("header_text"))
            body_fill = _coerce_rgb(item.get("body_fill"))
            body_text = _coerce_rgb(item.get("body_text"))
            report.table(
                item["df"],
                title=item.get("title"),
                x=x,
                y=y,
                w=w,
                h=h,
                row_h=float(item.get("row_h", 8)),
                col_widths=item.get("col_widths"),
                header_fill=header_fill if header_fill is not None else (31, 119, 180),
                header_text=header_text if header_text is not None else (255, 255, 255),
                body_fill=body_fill,
                body_text=body_text if body_text is not None else (0, 0, 0),
                value_formatters=item.get("value_formatters"),
                value_text_colors=item.get("value_text_colors"),
                cell_text_color=item.get("cell_text_color"),
                border=int(item.get("border", 1)),
                align=str(item.get("align", "C")),
                font_family=(str(item["font_family"]) if "font_family" in item else None),
                font_size=int(item.get("table_font_size", 10)),
                advance_cursor=advance_cursor,
            )
        else:
            raise ValueError(f"kind inválido: {kind!r}")


def build_pdf_from_items(
    *,
    items: Sequence[ReportItem],
    builder_kwargs: dict[str, Any] | None = None,
) -> bytes:
    """Atalho: cria ReportBuilder, renderiza items e retorna bytes.

    `builder_kwargs` é repassado para `ReportBuilder(**builder_kwargs)`.
    """

    report = ReportBuilder(**(builder_kwargs or {}))
    render_items(report, items)
    return report.bytes()
