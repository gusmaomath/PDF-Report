"""test_pdf_report.py

Script de teste (sem Streamlit) para validar e demonstrar a lib pdf_report.py.

Objetivo
- Gerar um PDF com vários casos de uso, cobrindo o máximo possível da API:
    - `items` (pipeline recomendado) com todos os `kind`
    - fluxo vs posicionamento absoluto (`advance_cursor`)
    - múltiplas páginas (automática e manual)
    - tabelas com estilos, col_widths, h (janela) e quebra de página
    - largura útil (`report.content_w`) vs largura da página (`report.page_w`)

Como rodar:
        python test_pdf_report.py

Saída:
        report_test.pdf (na mesma pasta)
"""

from __future__ import annotations

from pathlib import Path

import altair as alt
import pandas as pd

from pdf_report import (
    ReportBuilder,
    format_change,
    format_brl,
    make_top_bottom_bar_template,
    render_items,
    sign_text_color,
)


def _find_unicode_font_path() -> str | None:
    # Windows: tenta fontes comuns que suportam ▲▼◆
    candidates = [
        Path("C:/Windows/Fonts/seguisym.ttf"),
        Path("C:/Windows/Fonts/segoeui.ttf"),
        Path("C:/Windows/Fonts/arial.ttf"),
    ]
    for p in candidates:
        if p.exists():
            return str(p)
    return None


def main() -> None:
    out_path = Path(__file__).with_name("report_test.pdf")

    # Simula “os gráficos e tabelas já existem no sistema”
    df = pd.DataFrame(
        {
            "mes": ["Jan", "Fev", "Mar", "Abr", "Mai", "Jun"],
            "receita": [100, 140, 90, 160, 120, 180],
            "custo": [60, 80, 70, 90, 75, 110],
        }
    )
    df["lucro"] = df["receita"] - df["custo"]

    # Exemplo financeiro (cores por sinal + BRL/% + símbolos ▲▼◆)
    df_fin = pd.DataFrame(
        {
            "ativo": ["PETR4", "VALE3", "ITUB4", "BBDC4"],
            "pnl": [1200.50, -350.20, 0.0, 85.75],
            "var_pct": [1.85, -0.92, 0.0, 0.21],
        }
    )

    unicode_font = _find_unicode_font_path()

    # DataFrame maior para forçar múltiplas páginas na tabela
    df_big = pd.concat([df.assign(idx=i) for i in range(1, 41)], ignore_index=True)
    df_big = df_big[["idx", "mes", "receita", "custo", "lucro"]]

    chart_receita = (
        alt.Chart(df)
        .mark_line(point=True)
        .encode(x="mes", y="receita")
        .properties(width=500, height=250)
    )
    chart_lucro = (
        alt.Chart(df)
        .mark_bar()
        .encode(x="mes", y="lucro")
        .properties(width=500, height=250)
    )

    chart_scatter = (
        alt.Chart(df)
        .mark_circle(size=90)
        .encode(x="custo", y="receita", tooltip=["mes", "custo", "receita"])
        .properties(width=500, height=250)
    )

    report = ReportBuilder(
        page_template=make_top_bottom_bar_template(bar_hex="#800000", bar_h=3),
        unicode_font_path=unicode_font,
        unicode_font_family="UI",
    )

    # A partir daqui é só “layout”: os objetos já existem.
    gap = 6
    left_x = report.margin_left
    content_w = report.content_w
    col_w = (content_w - gap) / 2

    items = [
        # -------- Página 1 (fluxo + absoluto misturados) --------
        {"kind": "heading", "text": "Relatório de Teste", "level": 1},
        {
            "kind": "paragraph",
            "text": "Este PDF foi gerado pelo script test_pdf_report.py usando a lib pdf_report.py. Ele existe para validar múltiplos casos de uso.",
            "font_size": 11,
            "line_h": 6,
        },

        # Exemplo: cor no texto
        {"kind": "heading", "text": "Exemplo: cores e negrito em textos", "level": 2, "text_color": "#0D47A1"},
        {
            "kind": "paragraph",
            "text": "Negativo = vermelho, positivo = verde, neutro = amarelo (útil para P&L/variações).",
            "text_color": "#37474F",
        },
        {"kind": "paragraph", "text": "Este trecho está em negrito.", "bold": True},
        {"kind": "heading", "text": "1) Dois gráficos lado a lado (absoluto)", "level": 2},
        # Dois gráficos lado a lado (posicionamento absoluto)
        {
            "kind": "chart",
            "title": "Receita",
            "chart": chart_receita,
            "x": left_x,
            "y": 55,
            "w": col_w,
            "h": 70,
            "min_dpi": 300,
            "max_scale": 10,
            "pdf_style": True,
            "preserve_aspect": True,
            "advance_cursor": False,
        },
        {
            "kind": "chart",
            "title": "Lucro",
            "chart": chart_lucro,
            "x": left_x + col_w + gap,
            "y": 55,
            "w": col_w,
            "h": 70,
            "min_dpi": 300,
            "max_scale": 10,
            "pdf_style": True,
            "preserve_aspect": True,
            "advance_cursor": False,
        },
        # empurra o fluxo para baixo do bloco absoluto
        {"kind": "spacer", "h": 75},
        {"kind": "heading", "text": "2) Gráfico em fluxo (largura útil)", "level": 2},
        {
            "kind": "chart",
            "title": "Custo x Receita (scatter)",
            "chart": chart_scatter,
            "w": content_w,
            # Dica: sem `h` a altura fica proporcional (evita “achatado”).
            "min_dpi": 300,
            "max_scale": 10,
            "pdf_style": True,
            "preserve_aspect": True,
        },
        {"kind": "heading", "text": "3) Tabela pequena (estilo básico)", "level": 2},
        {
            "kind": "table",
            "df": df,
            "w": content_w,
            "row_h": 7,
            # Header custom (aceita RGB ou HEX)
            "header_fill": "#800000",
            "header_text": "#FFFFFF",
        },

        # Exemplo: tabela financeira com formatação BRL + cor por sinal
        {"kind": "heading", "text": "4) Tabela financeira (BRL/% com ▲▼◆ + cores)", "level": 2},
        {
            "kind": "table",
            "df": df_fin,
            "w": content_w,
            "row_h": 7,
            "header_fill": "#263238",
            "header_text": "#FFFFFF",
            "value_formatters": {
                "pnl": lambda v: format_change(v, kind="brl", symbol=True, symbol_position="prefix"),
                "var_pct": lambda v: format_change(v, kind="pct", symbol=True, symbol_position="prefix"),
            },
            "value_text_colors": {
                "pnl": lambda v: sign_text_color(v),
                "var_pct": lambda v: sign_text_color(v),
            },
        },
        # Parágrafo absoluto (não mexe no fluxo) como “selo”
        {
            "kind": "paragraph",
            "text": "Gerado automaticamente - uso interno",
            "x": left_x,
            "y": report.page_h - report.margin_bottom - 8,
            "w": content_w,
            "font_size": 9,
            "line_h": 4.5,
            "advance_cursor": False,
            "text_color": "#616161",
        },

        # -------- Página 2 (quebra manual) --------
        {"kind": "page"},
        {"kind": "heading", "text": "Página 2 - Tabela grande (múltiplas páginas)", "level": 2},
        {
            "kind": "paragraph",
            "text": "A tabela abaixo é grande e deve quebrar automaticamente em várias páginas. O header deve reaparecer após a quebra.",
        },
        {
            "kind": "table",
            "title": "Tabela grande (auto page break)",
            "df": df_big,
            "w": content_w,
            "row_h": 7,
            "col_widths": [14, 20, 40, 40, content_w - (14 + 20 + 40 + 40)],
            "header_fill": "#800000",
            "header_text": "#FFFFFF",
            "body_fill": "#F7F7F7",
            "body_text": "#000000",
            "border": 1,
            "align": "C",
            "font_family": "Helvetica",
            "table_font_size": 9,
        },

        # -------- Página 3 (janela de altura h) --------
        {"kind": "page"},
        {"kind": "heading", "text": "Página 3 - Tabela com janela (h)", "level": 2},
        {
            "kind": "paragraph",
            "text": "Aqui a tabela usa `h` para limitar a altura por página. Quando atingir a janela, deve quebrar página e continuar.",
        },
        {
            "kind": "table",
            "df": df_big,
            "x": left_x,
            "y": 60,
            "w": content_w,
            "h": 110,
            "row_h": 7,
            "col_widths": [14, 20, 40, 40, content_w - (14 + 20 + 40 + 40)],
            "header_fill": "#800000",
            "header_text": "#FFFFFF",
            "body_fill": None,
            "body_text": "#000000",
            "border": 1,
            "align": "L",
            "font_family": "Helvetica",
            "table_font_size": 9,
        },

        # -------- Última página (apêndice) --------
        {"kind": "page"},
        {"kind": "heading", "text": "Apêndice", "level": 2},
        {
            "kind": "paragraph",
            "text": "Dica de largura: normalmente use report.content_w (entre as margens). Para ocupar a página inteira, use x=0 e w=report.page_w (cuidado com área não-imprimível).",
        },
        {
            "kind": "paragraph",
            "text": "Exemplo: gráfico ocupando a página inteira (ignora margens).",
        },
        {
            "kind": "chart",
            "title": "Página inteira (x=0, w=page_w)",
            "chart": chart_receita,
            "x": 0,
            "w": report.page_w,
            # Sem `h`: mantém proporção e melhora legibilidade.
            "min_dpi": 300,
            "max_scale": 10,
            "pdf_style": True,
            "preserve_aspect": True,
        },
    ]

    render_items(report, items)
    pdf_bytes = report.bytes()
    out_path.write_bytes(pdf_bytes)
    print(f"OK: PDF gerado em: {out_path}")


if __name__ == "__main__":
    main()
