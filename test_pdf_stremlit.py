import streamlit as st
import altair as alt
import pandas as pd

from pdf_report import (
    build_pdf_from_items,
    format_change,
    format_brl,
    make_top_bottom_bar_template,
    sign_text_color,
)


def _find_unicode_font_path() -> str | None:
    candidates = [
        "C:/Windows/Fonts/seguisym.ttf",
        "C:/Windows/Fonts/segoeui.ttf",
        "C:/Windows/Fonts/arial.ttf",
    ]
    for p in candidates:
        try:
            with open(p, "rb"):
                return p
        except Exception:
            pass
    return None

# Forçar o tema para garantir consistência na exportação
alt.themes.enable("default") # Ou "streamlit", se preferir

data = pd.DataFrame({"categoria": ["A", "B", "C"], "valor": [10, 25, 15]})

chart_1 = (
    alt.Chart(data)
    .mark_bar(color="#1f77b4")
    .encode(x="categoria", y="valor")
    .properties(width=500, height=300)
)

chart_2 = (
    alt.Chart(data)
    .mark_line(point=True, color="#1f77b4")
    .encode(x="categoria", y="valor")
    .properties(width=500, height=300)
)

st.altair_chart(chart_1)
st.altair_chart(chart_2)

st.subheader("Exemplos de uso no PDF")
st.code(
    """# Ideia recomendada: gráficos/tabelas já existem no seu sistema.
# Você só monta uma lista de `items` e chama build_pdf_from_items(...)

from pdf_report import build_pdf_from_items, make_top_bottom_bar_template, format_brl, sign_text_color

items = [
  {"kind": "heading", "text": "Relatório", "level": 1},
    {"kind": "paragraph", "text": "Resumo...", "text_color": "#37474F"},

    # Cor em heading/paragraph
    {"kind": "heading", "text": "Destaque", "level": 2, "text_color": "#0D47A1"},
    {"kind": "paragraph", "text": "Alerta: volatilidade alta", "text_color": "#B71C1C"},

  # Fluxo (padrão): empurra o cursor e pagina automaticamente
    # Qualidade: a lib já aumenta o scale automaticamente para atingir um DPI mínimo.
    # Se quiser forçar, você pode passar min_dpi/max_scale.
    # Dica: se você não passar `h`, a lib calcula a altura proporcional (não fica achatado).
    {"kind": "chart", "title": "Gráfico 1", "chart": chart_1, "w": 186, "min_dpi": 260},
    {"kind": "table", "title": "Dados", "df": data, "w": 186, "row_h": 7},

    # Financeiro: BRL + cor por sinal (ex.: P&L)
    {
        "kind": "table",
        "title": "P&L (exemplo)",
        "df": df_fin,
        "w": 186,
        "row_h": 7,
        "value_formatters": {"pnl": lambda v: format_brl(v)},
        "value_text_colors": {"pnl": lambda v: sign_text_color(v)},
    },

  # Absoluto: controla x/y e não mexe no fluxo
    {"kind": "chart", "title": "Esquerda", "chart": chart_1, "x": 12, "y": 60, "w": 90, "h": 70, "advance_cursor": False, "min_dpi": 260},
    {"kind": "chart", "title": "Direita",  "chart": chart_2, "x": 108, "y": 60, "w": 90, "h": 70, "advance_cursor": False, "min_dpi": 260},
  {"kind": "spacer", "h": 70},

  # Quebra de página manual
  {"kind": "page"},
  {"kind": "heading", "text": "Apêndice", "level": 2},
]

pdf_bytes = build_pdf_from_items(
  items=items,
  builder_kwargs={"page_template": make_top_bottom_bar_template(bar_hex="#800000", bar_h=3)},
)
""",
    language="python",
)


def build_report_pdf() -> bytes:
    # Exemplo: DataFrame maior para forçar múltiplas páginas na tabela
    df_big = pd.concat([data.assign(idx=i) for i in range(1, 61)], ignore_index=True)
    df_big = df_big[["idx", "categoria", "valor"]]

    df_fin = pd.DataFrame(
        {
            "ativo": ["PETR4", "VALE3", "ITUB4", "BBDC4"],
            "pnl": [1200.50, -350.20, 0.0, 85.75],
            "var_pct": [1.85, -0.92, 0.0, 0.21],
        }
    )

    unicode_font = _find_unicode_font_path()

    # Repare: charts/tabelas já existem (chart_1, chart_2, data, df_big).
    # Aqui você só define o layout.
    items = [
        {"kind": "heading", "text": "Relatório (items)", "level": 1},
        {
            "kind": "paragraph",
            "text": "Este PDF foi gerado via build_pdf_from_items(items). O conteúdo é uma lista de blocos com kind + parâmetros.",
        },

        {"kind": "heading", "text": "0) Cores em textos", "level": 2, "text_color": "#0D47A1"},
        {"kind": "paragraph", "text": "Exemplo de texto neutro", "text_color": "#37474F"},
        {"kind": "paragraph", "text": "Exemplo de alerta (vermelho)", "text_color": "#B71C1C"},

        {"kind": "heading", "text": "1) Fluxo (paginado automaticamente)", "level": 2},
        {"kind": "paragraph", "text": "Os itens abaixo estão em fluxo (advance_cursor=True por padrão)."},
        {"kind": "chart", "title": "Gráfico 1 (fluxo)", "chart": chart_1, "w": 186, "min_dpi": 260},
        {
            "kind": "table",
            "title": "Tabela pequena (fluxo)",
            "df": data,
            "w": 186,
            "row_h": 7,
            "header_fill": "#800000",
            "header_text": "#FFFFFF",
        },

        {"kind": "heading", "text": "1.1) Financeiro: BRL + cores + setas", "level": 2},
        {
            "kind": "table",
            "title": "P&L e variação",
            "df": df_fin,
            "w": 186,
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

        {"kind": "heading", "text": "2) Absoluto (x/y fixos)", "level": 2},
        {"kind": "paragraph", "text": "Dois gráficos lado a lado com advance_cursor=False."},
        {"kind": "chart", "title": "Esquerda", "chart": chart_1, "x": 12, "y": 120, "w": 90, "h": 70, "advance_cursor": False, "min_dpi": 260},
        {"kind": "chart", "title": "Direita",  "chart": chart_2, "x": 108, "y": 120, "w": 90, "h": 70, "advance_cursor": False, "min_dpi": 260},
        {"kind": "spacer", "h": 65},

        {"kind": "page"},
        {"kind": "heading", "text": "3) Tabela grande (força múltiplas páginas)", "level": 2},
        {
            "kind": "paragraph",
            "text": "A tabela abaixo é grande e deve quebrar automaticamente em várias páginas, redesenhando o header.",
        },
        {
            "kind": "table",
            "df": df_big,
            "w": 186,
            "row_h": 7,
            "col_widths": [20, 80, 86],
            "header_fill": "#800000",
            "header_text": "#FFFFFF",
            "body_fill": "#F7F7F7",
            "body_text": "#000000",
            "border": 1,
            "align": "C",
            "font_family": "Helvetica",
            "table_font_size": 9,
        },
    ]

    return build_pdf_from_items(
        items=items,
        builder_kwargs={
            "page_template": make_top_bottom_bar_template(bar_hex="#800000", bar_h=3),
            "unicode_font_path": unicode_font,
            "unicode_font_family": "UI",
        },
    )


st.subheader("Gerar PDF")
if st.button("Gerar PDF"):
    with st.spinner("Gerando PDF..."):
        st.session_state["pdf_bytes"] = build_report_pdf()

pdf_bytes = st.session_state.get("pdf_bytes")
st.download_button(
    "Baixar relatório (PDF)",
    data=pdf_bytes if pdf_bytes is not None else b"",
    file_name="relatorio_items.pdf",
    mime="application/pdf",
    disabled=pdf_bytes is None,
)