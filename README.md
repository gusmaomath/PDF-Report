# PDF Report (Altair + FPDF)

Este projeto contém uma lib para gerar relatórios em PDF usando:
- **FPDF** (desenho do PDF)
- **Altair + vl-convert** (exporta gráficos Altair para PNG)
- **pandas** (tabelas a partir de `DataFrame`)

A implementação principal está em `pdf_report.py`.

## Instalação

Instale as dependências (exemplo):

```bash
pip install fpdf2 altair vl-convert-python pandas streamlit
```

Observação:
- O import usado pela lib é `from fpdf import FPDF` (pacote **fpdf2**).

---

## Passo a passo (básico → avançado)

### 0) O que esta lib resolve

- Gerar PDF (FPDF) com:
  - Títulos e textos (wrap automático)
  - Gráficos Altair exportados como PNG (via `vl_convert`)
  - Tabelas de `pandas.DataFrame`
  - Controle de posição/tamanho (`x`, `y`, `w`, `h`)
  - Dois modos de layout:
    - Fluxo (cursor): o conteúdo “vai empurrando” para baixo e pagina sozinho
    - Absoluto: você define `x`/`y` e posiciona exatamente
  - `page_template` opcional (para barras, header/rodapé, bordas etc.)

Unidades:
- Todas as posições e tamanhos são em **mm**.

---

### 1) Começo rápido (modo fluxo)

```python
import pandas as pd
import altair as alt

from pdf_report import ReportBuilder

df = pd.DataFrame({"categoria": ["A", "B"], "valor": [10, 20]})
chart = alt.Chart(df).mark_bar().encode(x="categoria", y="valor")

report = ReportBuilder()

report.heading("Meu relatório", level=1)
report.paragraph("Texto introdutório...")
report.chart(chart, title="Gráfico 1", w=180, h=80)
report.table(df, w=190, row_h=8)

pdf_bytes = report.bytes()
with open("report.pdf", "wb") as f:
    f.write(pdf_bytes)
```

Notas do layout:
- Fluxo é o padrão (`advance_cursor=True`).
- Para posicionar em coordenadas fixas, use `advance_cursor=False`.

---

### 2) Template de página (deixa mais bonito)

Você pode passar `page_template` no `ReportBuilder(...)`.
Essa função roda automaticamente em **toda página criada** (inclusive nas quebras automáticas).

#### 2.1) Template simples (header/rodapé/borda)

```python
from pdf_report import ReportBuilder, make_simple_page_template

template = make_simple_page_template(
    header_left="Relatório de Vendas",
    footer_left="Confidencial",
    draw_border=True,
    show_page_number=True,
)
report = ReportBuilder(page_template=template)
```

#### 2.2) Template com barras (#800000)

```python
from pdf_report import ReportBuilder, make_top_bottom_bar_template

report = ReportBuilder(
    page_template=make_top_bottom_bar_template(bar_hex="#800000", bar_h=6)
)
```

#### 2.3) Template totalmente custom

```python
from pdf_report import ReportBuilder

def my_template(report: ReportBuilder) -> None:
    pdf = report.pdf
    pdf.set_draw_color(180, 180, 180)
    pdf.rect(8, 8, report.page_w - 16, report.page_h - 16)
    pdf.set_font("Helvetica", "B", 12)
    pdf.text(12, 14, "Meu Relatório")

report = ReportBuilder(page_template=my_template)
```

Observação: o template deve, preferencialmente, só **DESENHAR** e não depender do cursor.
O cursor do conteúdo sempre é resetado para `margin_top` ao criar a página.

---

### 3) Posicionamento absoluto (grid / duas colunas)

Use `advance_cursor=False` para desenhar em coordenadas fixas e, depois,
use `set_cursor(y=...)` para “continuar” o fluxo abaixo do bloco.

```python
report = ReportBuilder()
report.heading("Dashboard (2 colunas)")

left_x = 12
gap = 6
col_w = (report.content_w - gap) / 2
top_y = report.y

report.chart(chart_receita, x=left_x, y=top_y, w=col_w, h=60, advance_cursor=False)
report.chart(chart_lucro, x=left_x + col_w + gap, y=top_y, w=col_w, h=60, advance_cursor=False)

report.set_cursor(y=top_y + 60 + 6)
report.paragraph("Interpretação: ...")
```

---

### 4) Modelo recomendado no “sistema”: `items` (SIMPLES)

Quando gráficos e tabelas já existem no seu sistema, você só monta uma lista de `items`
com parâmetros e chama `build_pdf_from_items(...)`.

```python
import pandas as pd
import altair as alt

from pdf_report import build_pdf_from_items, make_top_bottom_bar_template

# chart_1, chart_2 e df já existem no seu sistema
df = pd.DataFrame({"categoria": ["A", "B"], "valor": [10, 20]})
chart_1 = alt.Chart(df).mark_bar().encode(x="categoria", y="valor")

items = [
    {"kind": "heading", "text": "Relatório", "level": 1},
    {"kind": "paragraph", "text": "Resumo...", "font_size": 11, "line_h": 6},
    {"kind": "chart", "title": "Gráfico A", "chart": chart_1, "w": 186, "h": 70, "scale": 3, "min_dpi": 260},
    {"kind": "table", "title": "Dados", "df": df, "w": 186, "row_h": 7},
]

pdf_bytes = build_pdf_from_items(
    items=items,
    builder_kwargs={
        "page_template": make_top_bottom_bar_template(bar_hex="#800000", bar_h=6)
    },
)
```

---

### 5) `items` (COMPLEXO): layout, posições, páginas e estilos por item

```python
left_x = 12
top_y = 40
gap = 6
content_w = 210 - 12 - 12
col_w = (content_w - gap) / 2

items = [
    {"kind": "heading", "text": "Relatório Completo", "level": 1},
    {"kind": "paragraph", "text": "Introdução...", "y": 28},

    {"kind": "chart", "title": "Receita", "chart": chart_receita, "x": left_x, "y": top_y, "w": col_w, "h": 55,
     "scale": 3, "min_dpi": 260, "advance_cursor": False},
    {"kind": "chart", "title": "Lucro", "chart": chart_lucro, "x": left_x + col_w + gap, "y": top_y, "w": col_w, "h": 55,
     "scale": 3, "min_dpi": 260, "advance_cursor": False},

    {"kind": "spacer", "h": 65},

    {
        "kind": "table",
        "title": "Tabela (paginada)",
        "df": df,
        "x": left_x,
        "w": content_w,
        "h": 90,
        "row_h": 7,
        "col_widths": [50, 80, 56],
        "header_fill": "#800000",
        "header_text": "#FFFFFF",
        "body_fill": "#F7F7F7",
        "body_text": "#000000",
        "border": 1,
        "align": "C",
        "font_family": "Helvetica",
        "table_font_size": 9,
    },

    {"kind": "page"},
    {"kind": "heading", "text": "Apêndice", "level": 2},
    {"kind": "paragraph", "text": "Texto..."},
]
```

#### 5.1) Explicação do exemplo (parâmetro por parâmetro)

Cada item é um dicionário com um `kind` (tipo do bloco). O `render_items(...)` lê o `kind`
e chama o método correspondente do `ReportBuilder`.

- `kind="heading"`:
  - `text`: texto do título
  - `level`: nível do título (1 maior, 2 médio, 3 menor...)

- `kind="paragraph"`:
  - `text`: texto do parágrafo
  - `y`: posição vertical (mm). No modo fluxo (`advance_cursor=True`), funciona como “se o cursor estiver acima de Y, pula para Y e escreve dali”.

- `kind="chart"` (Receita/Lucro):
  - `title`: título opcional acima do gráfico
  - `chart`: o objeto Altair (`alt.Chart`) já pronto
  - `x`/`y`: posição (mm) do canto superior esquerdo
  - `w`/`h`: largura/altura (mm) no PDF
    - se `h` não for passado, a lib calcula mantendo proporção do PNG
  - `scale`: escala base do PNG via `vl_convert` (a lib pode aumentar automaticamente)
  - `min_dpi`: garante densidade mínima (melhora legibilidade)
  - `advance_cursor=False`: posicionamento absoluto (não empurra o fluxo)

- `kind="spacer"`:
  - `h`: quantos mm avançar o cursor

- `kind="table"`:
  - `df`: DataFrame a ser desenhado
  - `x`/`y`: posição (mm) do canto superior esquerdo
  - `w`: largura total (mm)
  - `h`: altura máxima (mm) da região por página; ao estourar, quebra página e continua (redesenhando header)
  - `row_h`: altura (mm) de cada linha
  - `col_widths`: largura (mm) de cada coluna
  - `header_fill`/`header_text`: cores do header (HEX `#RRGGBB` ou tupla `(R,G,B)`)
  - `body_fill`/`body_text`: cores do corpo
  - `border`: borda das células (1 desenha; 0 sem borda)
  - `align`: alinhamento do texto ("L", "C", "R")
  - `font_family`: fonte (ex.: Helvetica)
  - `table_font_size`: tamanho da fonte da tabela

- `kind="page"`:
  - quebra de página manual

#### 5.2) Referência rápida: todos os `kind` e parâmetros possíveis

Regras gerais:
- `advance_cursor=True` (padrão): modo fluxo (empurra cursor e pagina automaticamente)
- `advance_cursor=False`: modo absoluto (desenha no lugar, não mexe no cursor)

Campos compartilhados (quando aplicável):
- `x` (float): posição horizontal
- `y` (float): posição vertical
- `w` (float): largura
- `h` (float): altura (ou altura máxima da região, no caso de tabela)
- `advance_cursor` (bool)

`kind = "heading"` → `ReportBuilder.heading(...)`
- `text` (str)
- `level` (int, padrão 1)
- `x`/`y`/`w` (float, opcionais)
- `advance_cursor` (bool, padrão True)

`kind = "paragraph"` → `ReportBuilder.paragraph(...)`
- `text` (str)
- `font_size` (int, padrão 11)
- `line_h` (float, padrão 6)
- `x`/`y`/`w` (float, opcionais)
- `advance_cursor` (bool, padrão True)

`kind = "chart"` → `ReportBuilder.chart(...)`
- `chart` (alt.Chart)
- `title` (str, opcional)
- `x`/`y`/`w`/`h` (float, opcionais)
- `advance_cursor` (bool, padrão True)
- Qualidade/estilo:
  - `scale` (int, padrão 3)
  - `min_dpi` (int, padrão 220)
  - `max_scale` (int, padrão 8)
  - `preserve_aspect` (bool, padrão True)
  - `pdf_style` (bool, padrão True)

`kind = "table"` → `ReportBuilder.table(...)`
- `df` (pd.DataFrame)
- `title` (str, opcional)
- `row_h` (float, padrão 8)
- `col_widths` (Sequence[float], opcional)
- `header_fill`/`header_text`/`body_fill`/`body_text` (HEX `#RRGGBB` ou `(R,G,B)`)
- `border` (int, padrão 1)
- `align` (str, padrão "C")
- `font_family` (str, padrão "Helvetica")
- `table_font_size` (int, padrão 10)
- `x`/`y`/`w`/`h` (float, opcionais)
- `advance_cursor` (bool, padrão True)

`kind = "spacer"` → `ReportBuilder.spacer(...)`
- `h` (float, padrão 4)

`kind = "page"` → `ReportBuilder.add_page()`
- sem parâmetros

---

### 6) Cor do header da tabela

#### 6.1) Diretamente no método

```python
report.table(df, header_fill=(128, 0, 0), header_text=(255, 255, 255))
```

#### 6.2) Via `items` (hex ou RGB)

```python
{"kind": "table", "df": df, "w": 186, "header_fill": "#800000", "header_text": "#FFFFFF"}
```

---

### 7) “Largura da folha”

- Largura útil (entre as margens): `report.content_w`
  - Gráfico: `report.chart(chart, w=report.content_w)`
  - Tabela: `report.table(df, w=report.content_w)`
- Página inteira (ignora margens): `x=0` e `w=report.page_w`
  - Gráfico: `report.chart(chart, x=0, w=report.page_w)`
  - Tabela: `report.table(df, x=0, w=report.page_w)`

Observação: pode encostar na área não-imprimível de algumas impressoras.

---

### 8) Múltiplas páginas (como funciona e como configurar)

#### 8.1) Quebra automática (modo fluxo)

- Quando você usa `advance_cursor=True` (padrão), o `ReportBuilder` trabalha em modo fluxo.
- Antes de desenhar um bloco, ele garante espaço; se não couber, cria uma nova página automaticamente.

Exemplo:

```python
from pdf_report import ReportBuilder, make_top_bottom_bar_template

report = ReportBuilder(page_template=make_top_bottom_bar_template(bar_hex="#800000", bar_h=3))
report.heading("Relatório", level=1)

for i in range(80):
    report.paragraph(f"Linha {i}: texto longo...")
```

#### 8.2) Quebra manual

- Para forçar uma nova página:

```python
report.add_page()
```

- Com `items`:

```python
{"kind": "page"}
```

#### 8.3) Template em todas as páginas

O `page_template` é aplicado automaticamente toda vez que uma página é criada:
- no começo do PDF
- em quebras automáticas
- em `report.add_page()`
- em `items`: `{"kind": "page"}`

Importante:
- Ao criar uma nova página, o cursor volta para o topo útil (`margin_top`).
- Por isso, no template, prefira só desenhar (barras, borda, header/rodapé) e não depender do cursor.

#### 8.4) Coordenadas A4, margens e área útil

Sistema de coordenadas (FPDF):
- Origem **(0, 0)** = canto superior esquerdo
- **X** cresce para a direita, **Y** cresce para baixo
- Unidade: **mm**

A4 (retrato):
- Largura: **210 mm**
- Altura: **297 mm**

Área útil (considerando margens):
- X útil: de **`margin_left`** até **`page_w - margin_right`**
- Y útil: de **`margin_top`** até **`page_h - margin_bottom`**
- Largura útil: **`page_w - margin_left - margin_right`** (`report.content_w`)
- Altura útil: **`page_h - margin_top - margin_bottom`**

Exemplo com margens de 12 mm (padrão do `ReportBuilder`):
- X útil: de **12** até **198**
- Y útil: de **12** até **285**
- Largura útil: **186 mm** (`report.content_w`)
- Altura útil: **273 mm**

Observação (template):
- O `make_simple_page_template(...)` garante margens mínimas por padrão
  (esquerda/direita **>= 12 mm**, topo **>= 22 mm**, rodapé **>= 18 mm**) e pode impor uma margem uniforme
  com `page_margin=...`.

Você pode configurar margens:

```python
report = ReportBuilder(margin_left=12, margin_right=12, margin_top=12, margin_bottom=12)
```

#### 8.5) Tabelas e múltiplas páginas

- `report.table(...)` já continua em novas páginas quando necessário.
- Se você passar `h`, a tabela respeita uma “janela” de altura por página e, ao estourar,
  abre uma página nova e continua (redesenhando o header).

Exemplo:

```python
report.heading("Tabela grande", level=2)
report.table(df_grande, w=report.content_w, row_h=7, header_fill=(128, 0, 0))
```

Dica:
- Se estiver usando posicionamento absoluto (`advance_cursor=False`) e quer controlar exatamente
  em qual Y a tabela começa em cada página, passe `x`/`y` e/ou use `h`.

---

## Qualidade dos gráficos (recomendado)

Para gráficos legíveis no PDF:
- Dê um tamanho base no Altair: `.properties(width=500, height=300)` (ou maior)
- Use `min_dpi` alto (ex.: 260–320)
- Evite passar `h` muito pequeno; se não precisar, não passe `h`
- Se precisar de caixa `w`/`h`, deixe `preserve_aspect=True` (padrão)
- `pdf_style=True` (padrão) força fundo branco e aumenta fontes

---

## Personalização (cores e financeiro)

### Texto com cor

Você pode escolher a cor do texto em `heading(...)` e `paragraph(...)` (RGB ou HEX):

```python
from pdf_report import ReportBuilder

report = ReportBuilder()
report.heading("Resumo", level=2, text_color="#0D47A1")
report.paragraph("Alerta: risco elevado", text_color=(183, 28, 28))
```

Com `items`:

```python
items = [
  {"kind": "heading", "text": "Resumo", "level": 2, "text_color": "#0D47A1"},
  {"kind": "paragraph", "text": "Alerta: risco elevado", "text_color": (183, 28, 28)},
]
```

### Texto em negrito

Você pode controlar negrito em títulos e parágrafos:

```python
from pdf_report import ReportBuilder

report = ReportBuilder()
report.heading("Destaque", level=2, bold=True)
report.paragraph("Este parágrafo está em negrito.", bold=True)
```

Com `items`:

```python
items = [
  {"kind": "heading", "text": "Destaque", "level": 2, "bold": True},
  {"kind": "paragraph", "text": "Este parágrafo está em negrito.", "bold": True},
]
```

### Tabelas: formatação BRL + cor por sinal

Para casos comuns do mercado financeiro (variação/resultado), a tabela aceita:
- `value_formatters`: formata o texto de cada célula por coluna
- `value_text_colors` (ou `cell_text_color`): define cor por valor

Exemplo: coluna em reais + lucro (negativo vermelho, positivo verde, zero amarelo):

```python
import pandas as pd
from pdf_report import ReportBuilder, format_brl, sign_text_color

df = pd.DataFrame({
    "ativo": ["PETR4", "VALE3", "ITUB4"],
    "pnl": [1200.50, -350.20, 0.0],
})

report = ReportBuilder()
report.table(
    df,
    w=report.content_w,
    value_formatters={"pnl": lambda v: format_brl(v)},
    value_text_colors={"pnl": lambda v: sign_text_color(v)},
)
```

#### Auto-fit de colunas (sem `col_widths`)

Se você **não passar** `col_widths`, a tabela tenta ajustar as larguras automaticamente:

- Mede o header + conteúdo (scan de até ~200 linhas)
- Considera `value_formatters` (ou seja: se você formata como BRL, a largura considera o texto formatado)
- Respeita uma largura mínima por coluna (para não colapsar)
- Depois normaliza para caber em `w` (`report.content_w` se `w` não for passado)

Na prática:

```python
report.table(df, w=report.content_w, value_formatters={"pnl": lambda v: format_brl(v)})
```

Se ainda ficar apertado, as duas soluções mais diretas são:
- aumentar `w` (se você tiver espaço) ou
- passar `col_widths` manualmente (quando você quer controle total).

#### Indicador colorido sem criar coluna de texto

Um padrão útil é manter a coluna “indicador” com o mesmo número do `pnl` (assim a cor por sinal funciona),
e só transformar em ▲▼◆ via `value_formatters`:

```python
import pandas as pd
from pdf_report import ReportBuilder, sign_arrow, sign_text_color

df = pd.DataFrame({
  "ativo": ["PETR4", "VALE3", "ITUB4"],
  "pnl": [1200.50, -350.20, 0.0],
})

df["dir"] = df["pnl"]  # mantém numérico; a formatação vira a seta

report = ReportBuilder()
report.table(
  df,
  w=report.content_w,
  value_formatters={"dir": lambda v: sign_arrow(v)},
  value_text_colors={"dir": lambda v: sign_text_color(v)},
)
```

Com `items`:

```python
items = [
  {
    "kind": "table",
    "df": df,
    "w": 186,
    "value_formatters": {"pnl": lambda v: format_brl(v)},
    "value_text_colors": {"pnl": lambda v: sign_text_color(v)},
  }
]
```

### Setas de subida/queda (variação)

Você pode montar uma coluna “indicador” e usar setas simples:

```python
from pdf_report import sign_arrow

df["dir"] = df["pnl"].map(lambda v: sign_arrow(v))  # padrão: ▲ / ▼ / ◆ (requer fonte Unicode para ficar bonito)
```

### `format_change`: seta + valor formatado (BRL / % / número)

Se você quiser imprimir **a seta junto com o valor** (ex.: "▲ R$ 1.234,56"), use `format_change`:

```python
import pandas as pd
from pdf_report import ReportBuilder, format_change, sign_text_color

df = pd.DataFrame({
  "ativo": ["PETR4", "VALE3", "ITUB4"],
  "pnl": [1200.50, -350.20, 0.0],
  "ret_%": [0.92, -0.31, 0.0],
})

report = ReportBuilder()
report.table(
  df,
  w=report.content_w,
  value_formatters={
    "pnl": lambda v: format_change(v, kind="brl", symbol_position="prefix"),
    "ret_%": lambda v: format_change(v, kind="pct", decimals=2, symbol_position="prefix"),
  },
  value_text_colors={
    "pnl": lambda v: sign_text_color(v),
    "ret_%": lambda v: sign_text_color(v),
  },
)
```

Dica: se você preferir a seta depois do valor, use `symbol_position="suffix"`.

## Unicode (caracteres especiais)

As fontes padrão do FPDF (ex.: Helvetica) não suportam Unicode completo.
A lib normaliza textos automaticamente (substitui “—”, aspas curvas, etc.) para evitar erro.

### Quando usar

Use fonte Unicode (TTF) quando você quiser caracteres como:
- ▲ ▼ ◆ (indicadores)
- bullets mais ricos
- símbolos que não existem em Latin-1

Se você não configurar uma fonte TTF, esses caracteres podem aparecer como `?`.

### Como habilitar (Windows)

No Windows, você pode apontar direto para uma fonte em `C:\\Windows\\Fonts`.
Exemplos comuns (podem variar por máquina):

```python
from pdf_report import ReportBuilder

report = ReportBuilder(
  unicode_font_path=r"C:\\Windows\\Fonts\\seguisym.ttf",
  unicode_font_family="SegoeUISymbol",
)
```

Outra opção que costuma existir:

```python
report = ReportBuilder(
  unicode_font_path=r"C:\\Windows\\Fonts\\segoeui.ttf",
  unicode_font_family="SegoeUI",
)
```

Importante:
- Ao passar `unicode_font_path=...`, a lib passa a usar essa família por padrão em `heading`, `paragraph`, `table` e templates.
- Se a fonte escolhida não tiver o glifo (ex.: ▲), ele ainda pode virar `?` — nesse caso, tente outra TTF.

### Garantia de compatibilidade

- Sem Unicode TTF: a lib converte alguns caracteres para ASCII automaticamente.
- Com Unicode TTF: a lib preserva Unicode (mantendo apenas normalizações “seguras”, como travessões e aspas curvas).

### Troubleshooting rápido

- Seta (▲▼◆) aparece como `?`: configure `unicode_font_path` com uma TTF que tenha esses glifos (ex.: `seguisym.ttf`).
- Erro `FPDFUnicodeEncodingException`: você está usando fonte core (Latin-1) com caracteres fora do conjunto; use `unicode_font_path`.
- Colunas da tabela “espremidas”: passe `w=report.content_w`, remova `col_widths` para auto-fit, reduza `font_size` ou defina `col_widths` manualmente.
- Quer evitar Unicode de propósito: use `sign_arrow(..., up="^", down="v", flat="-")`.

---

## Exemplos prontos

- `test_pdf_report.py`: gera um PDF no disco com vários casos
- `test_pdf_stremlit.py`: app Streamlit com botão para gerar/baixar PDF
