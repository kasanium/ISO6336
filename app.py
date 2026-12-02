import io
from reportlab.pdfgen import canvas
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
import textwrap
from contextlib import redirect_stdout
from pathlib import Path
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import streamlit as st

from calculos import executar_calculos
from curva_de_torque import analisar_curva
from selecionar_caso import (
    ARQUIVO_BANCO,
    ABA_PARES,
    MAPA_COLUNAS,
    MAPA_COLUNAS_PARES,
    _montar_gear,
    _montar_system,
    _valor,
    _valor_booleano,
)

MATERIAIS_ISO = ["20MnCr5", "18CrNiMo7-6", "42CrMo4", "EN-GJS-600-3"]

st.set_page_config(page_title="Calculadora de Engrenagens", layout="wide")
st.title("⚙️ Cálculos e Dimensionamento de Engrenagens (ISO 6336)")


# --- FUNÇÕES DE CACHE PARA O EXCEL ---
@st.cache_data
def listar_caixas_disponiveis(caminho_excel: Path) -> list[str]:
    xl = pd.ExcelFile(caminho_excel)
    return [aba for aba in xl.sheet_names if aba != ABA_PARES]


@st.cache_data
def carregar_aba(caminho_excel: Path, nome_aba: str) -> pd.DataFrame:
    return pd.read_excel(caminho_excel, sheet_name=nome_aba)

def criar_pdf_relatorio(texto: str) -> bytes:
    """Gera um PDF monoespaçado a partir do texto do terminal usando ReportLab (Suporte UTF-8)."""
    buffer = io.BytesIO()
    
    # Criar o canvas A4 padrão
    c = canvas.Canvas(buffer, pagesize=A4)
    largura_max, altura_max = A4
    
    # Margens e espaçamento
    margem_esq = 15 * mm
    y_inicial = altura_max - 15 * mm
    espacamento_linha = 4 * mm
    y_atual = y_inicial
    
    # Define a fonte monoespaçada nativa do PDF (Courier suporta a maioria do UTF-8 via Reportlab)
    c.setFont("Courier", 9)
    
    # Quebrar o texto em linhas e processar
    linhas = texto.split('\n')
    
    for linha in linhas:
        # Se a linha for muito longa, quebra em mais de uma para não sair da folha
        linhas_quebradas = textwrap.wrap(linha, width=95) if linha.strip() else [""]
        
        for pedaco in linhas_quebradas:
            # Se chegar no fim da página, cria uma nova
            if y_atual < 15 * mm:
                c.showPage()
                c.setFont("Courier", 9)
                y_atual = y_inicial
                
            c.drawString(margem_esq, y_atual, pedaco)
            y_atual -= espacamento_linha
            
    c.save()
    return buffer.getvalue()

# --- FUNÇÃO DE FORMULÁRIO DE ENGRENAGEM ---
def formulario_engrenagem(prefixo: str, padrao: dict, sufixo_key: str) -> dict:
    """Cria os campos editáveis para uma engrenagem (Pinhão ou Coroa)."""
    st.markdown("##### Identificação e Geometria Principal")
    
    # Novo campo para o Código da Engrenagem
    codigo_engrenagem = st.text_input(
        "Código da Engrenagem", value=str(padrao.get("codigo_engrenagem", "")), key=f"{prefixo}_cod_{sufixo_key}",
        help="**[OPCIONAL]** Código ou nome de identificação da engrenagem. Usado apenas para exibição no relatório.",
    )

    c1, c2, c3, c4 = st.columns(4)
    z = c1.number_input(
        "Nº de Dentes (z) *", min_value=0, value=int(padrao.get("z", 0)), step=1, key=f"{prefixo}_z_{sufixo_key}",
        help="**[OBRIGATÓRIO]** Número de dentes (`z`).",
    )
    mn = c2.number_input(
        "Módulo Normal mn (mm) *", value=float(padrao.get("mn", 0.0)), format="%.4f", key=f"{prefixo}_mn_{sufixo_key}",
        help="**[OBRIGATÓRIO]** Módulo normal em mm (`mn`).",
    )
    ang_pressao = c3.number_input(
        "Ângulo de Pressão (°) *", value=float(padrao.get("angulo_pressao_graus", 0.0)), format="%.2f", key=f"{prefixo}_ap_{sufixo_key}",
        help="**[OBRIGATÓRIO]** Ângulo de pressão normal em graus (`angulo_pressao_graus`), normalmente 20°.",
    )
    ang_helice = c4.number_input(
        "Ângulo de Hélice (°)", value=float(padrao.get("angulo_helice_graus", 0.0)), format="%.2f", key=f"{prefixo}_ah_{sufixo_key}",
        help="**[OPCIONAL]** Ângulo de hélice em graus (`angulo_helice_graus`). Se não fornecido, assume 0 (engrenagem de dentes retos).",
    )

    c5, c6, c7, c8 = st.columns(4)
    do = c5.number_input(
        "Diâmetro Primitivo do (mm) *", value=float(padrao.get("do", 0.0)), format="%.4f", key=f"{prefixo}_do_{sufixo_key}",
        help="**[OBRIGATÓRIO]** Diâmetro primitivo em mm (`do`).",
    )
    d_ext = c6.number_input(
        "Diâm. Externo d_ext (mm) *", value=float(padrao.get("d_ext", 0.0)), format="%.4f", key=f"{prefixo}_dext_{sufixo_key}",
        help="**[OBRIGATÓRIO]** Diâmetro externo ou de cabeça em mm (`d_ext`).",
    )
    d_raiz = c7.number_input(
        "Diâm. de Raiz d_raiz (mm) *", value=float(padrao.get("d_raiz", 0.0)), format="%.4f", key=f"{prefixo}_draiz_{sufixo_key}",
        help="**[OBRIGATÓRIO]** Diâmetro interno ou de raiz em mm (`d_raiz`).",
    )
    largura_face = c8.number_input(
        "Largura de Face (mm) *", value=float(padrao.get("largura_face", 0.0)), format="%.2f", key=f"{prefixo}_b_{sufixo_key}",
        help="**[OBRIGATÓRIO]** Largura de face em mm (`largura_face`).",
    )

    st.markdown("##### Perfil, Ferramenta e Chanfro")
    cp1, cp2, cp3, cp4, cp5 = st.columns(5)
    usa_sn_padrao = padrao.get("x") is None and padrao.get("sn") is not None
    tipo_perfil = cp1.selectbox(
        "Definir perfil por: *",
        ["x (Deslocamento)", "sn (Espessura Circular)"],
        index=1 if usa_sn_padrao else 0,
        key=f"{prefixo}_tipo_x_{sufixo_key}",
        help="**[OBRIGATÓRIO: informe x ou sn]** Dos campos `x` e `sn`, apenas um deve ser informado. Se ambos forem fornecidos, o cálculo utilizará o valor de `x`.",
    )
    if tipo_perfil.startswith("x"):
        x = cp2.number_input(
            "Coeficiente x *", value=float(padrao.get("x") or 0.0), format="%.4f", key=f"{prefixo}_x_{sufixo_key}",
            help="**[OBRIGATÓRIO se sn não for informado]** Coeficiente de deslocamento de perfil (`x`).",
        )
        sn = None
    else:
        sn = cp2.number_input(
            "Espessura sn (mm) *", value=float(padrao.get("sn") or 0.0), format="%.4f", key=f"{prefixo}_sn_{sufixo_key}",
            help="**[OBRIGATÓRIO se x não for informado]** Espessura circular normal no diâmetro primitivo em mm (`sn`); usada para calcular `x` quando `x=None`.",
        )
        x = None

    raio_pe = cp3.number_input(
        "Raio do Pé (mm)", value=float(padrao.get("raio_pe_dente", 0.0)), format="%.3f", key=f"{prefixo}_rfp_{sufixo_key}",
        help="**[OPCIONAL]** Raio de arredondamento do pé do dente em mm (`raio_pe_dente`). Se omitido, é aproximado por 0,4*mn.",
    )
    pr = cp4.number_input(
        "Protuberância pr (mm)", value=float(padrao.get("pr", 0.0)), format="%.3f", key=f"{prefixo}_pr_{sufixo_key}",
        help="**[OPCIONAL]** Protuberância da ferramenta em mm (`pr`); use 0 se não houver.",
    )
    q = cp5.number_input(
        "Rebaixo q (mm)", value=float(padrao.get("q", 0.0)), format="%.3f", key=f"{prefixo}_q_{sufixo_key}",
        help="**[OPCIONAL]** Parâmetro de rebaixo / undercut em mm (`q`); use 0 se não houver.",
    )

    cc1, cc2, cc3, cc4 = st.columns(4)
    d_chanfro_input = cc1.number_input(
        "d_inicio_chanfro (mm)", value=float(padrao.get("d_inicio_chanfro") or 0.0), format="%.3f", key=f"{prefixo}_dch_{sufixo_key}",
        help="**[OPCIONAL]** Diâmetro de cabeça utilizável em mm (`d_inicio_chanfro`), até o início do chanfro. Se não houver chanfro na cabeça do dente, deixe 0.",
    )
    d_inicio_chanfro = None if d_chanfro_input == 0.0 else d_chanfro_input

    recuo_cabeca = cc2.number_input(
        "Recuo de Cabeça (µm)", value=float(padrao.get("recuo_cabeca", 0.0)), format="%.2f", key=f"{prefixo}_rec_{sufixo_key}",
        help="**[OPCIONAL]** Recuo de cabeça em µm (`recuo_cabeca`). Se não houver recuo de cabeça, deixe 0.",
    )
    d_inicio_recuo = cc3.number_input(
        "Diâm. Início Recuo (mm)", value=float(padrao.get("d_inicio_recuo", 0.0)), format="%.3f", key=f"{prefixo}_drec_{sufixo_key}",
        help="**[OPCIONAL]** Diâmetro de início do recuo de cabeça em mm (`d_inicio_recuo`). Se não houver recuo de cabeça, deixe 0.",
    )
    crowning = cc4.number_input(
        "Crowning (µm)", value=float(padrao.get("crowning", 0.0)), format="%.2f", key=f"{prefixo}_crw_{sufixo_key}",
        help="**[OPCIONAL]** Crowning longitudinal em µm (`crowning`). Assume 0 se não houver.",
    )

    st.markdown("##### Material, Rugosidade e Montagem")
    cm1, cm2, cm3, cm4, cm5 = st.columns(5)
    mat_atual = padrao.get("material", "20MnCr5")
    idx_mat = MATERIAIS_ISO.index(mat_atual) if mat_atual in MATERIAIS_ISO else 0
    material = cm1.selectbox(
        "Material", MATERIAIS_ISO, index=idx_mat, key=f"{prefixo}_mat_{sufixo_key}",
        help="**[OPCIONAL]** Nome do material na biblioteca ISO 6336-5. Se omitido, usa o 20MnCr5 por padrão.",
    )
    classe_iso = cm2.number_input(
        "Classe ISO", min_value=0, max_value=12, value=int(padrao.get("classe_ISO", 0)), step=1, key=f"{prefixo}_iso_{sufixo_key}",
        help="**[OPCIONAL]** Classe de tolerância ISO (`classe_ISO`). Se omitido, usa 9 por padrão.",
    )

    usa_hb_padrao = padrao.get("HRC") is None and padrao.get("HB") is not None
    tipo_dureza = cm3.selectbox(
        "Unidade de Dureza", ["HRC", "HB"], index=1 if usa_hb_padrao else 0, key=f"{prefixo}_tdur_{sufixo_key}",
        help="**[OPCIONAL]** Unidade de dureza: HB ou HRC.",
    )
    if tipo_dureza == "HRC":
        hrc = cm4.number_input(
            "Dureza HRC", value=float(padrao.get("HRC") or 0.0), format="%.1f", key=f"{prefixo}_hrc_{sufixo_key}",
            help="**[OPCIONAL]** Dureza Rockwell C. Se omitido, usa 480HB (aprox. 50HRC) por padrão.",
        )
        hb = None
    else:
        hb = cm4.number_input(
            "Dureza HB", value=float(padrao.get("HB") or 0.0), format="%.1f", key=f"{prefixo}_hb_{sufixo_key}",
            help="**[OPCIONAL]** Dureza Brinell. Se omitido, usa 480HB (aprox. 50HRC) por padrão.",
        )
        hrc = None

    d_furo = cm5.number_input(
        "Diâm. Eixo (mm)", value=float(padrao.get("d_furo", 0.0)), format="%.2f", key=f"{prefixo}_dfuro_{sufixo_key}",
        help="**[OPCIONAL]** Diâmetro do eixo em mm. Use 0 se a engrenagem for maciça/fixa no eixo.",
    )
    
    cr1, cr2, cr3, cr4, cr5, cr6 = st.columns(6)
    rz_raiz = cr1.number_input(
        "Rug. Raiz Rz (µm)", value=float(padrao.get("Rz_raiz", 0.0)), format="%.2f", key=f"{prefixo}_rzr_{sufixo_key}",
        help="**[OPCIONAL]** Rugosidade média na raiz do dente em µm. Se omitido, usa 12,5µm.",
    )
    rz_dente = cr2.number_input(
        "Rug. Flanco Rz (µm)", value=float(padrao.get("Rz_dente", 0.0)), format="%.2f", key=f"{prefixo}_rzd_{sufixo_key}",
        help="**[OPCIONAL]** Rugosidade média do flanco do dente em µm. Se omitido, usa 2,5µm.",
    )
    dist_mancais = cr3.number_input(
        "Dist. Mancais (mm)", value=float(padrao.get("dist_entre_mancais", 0.0)), format="%.2f", key=f"{prefixo}_dmanc_{sufixo_key}",
        help="**[OPCIONAL]** Distância entre mancais em mm. Se omitido, usa 445,1mm, distância entre os mancais da G-85.",
    )
    deslocamento = cr4.number_input(
        "Deslocamento s (mm)", value=float(padrao.get("deslocamento", 0.0)), format="%.3f", key=f"{prefixo}_desl_{sufixo_key}",
        help="**[OPCIONAL]** Distância entre o centro do entre mancais e o pinhão (ver imagem abaixo). Se não for informado, usa 50,0mm por padrão.",
    )
    k_linha = cr5.number_input(
        "Fator K_linha", value=float(padrao.get("K_linha", 0.0)), format="%.2f", key=f"{prefixo}_kl_{sufixo_key}",
        help="**[OPCIONAL]** Fator de montagem da engrenagem (ver imagem abaixo). Se omitido, usa -1 por padrão.",
    )
    corr_helice = cr6.selectbox(
        "Correção de Hélice",
        [False, True],
        index=1 if bool(padrao.get("correcao_helice", False)) else 0,
        format_func=lambda v: "Sim" if v else "Não",
        key=f"{prefixo}_ch_{sufixo_key}",
        help="**[OPCIONAL]** Indica se há modificação/correção de hélice (`correcao_helice`). Assume 'Não' (`False`) por padrão.",
    )

    # --- INÍCIO DA ÁREA DA IMAGEM ---
    with st.expander("🖼️️ Ver esquema visual (Deslocamento 's' e Fator 'K_linha')"):
        st.markdown("**Escolha de s e K_linha**")
        try:
            # O Streamlit vai tentar carregar a imagem desta rota:
            st.image("esquema_s.png", width=600)
        except FileNotFoundError:
            st.info("Para exibir o esquema aqui, salve a imagem como **'esquema_s.png'** na mesma pasta do `app.py`.")
    # --- FIM DA ÁREA DA IMAGEM ---

    # Monta o dicionário com os dados brutos
    engrenagem = dict(
        codigo_engrenagem=codigo_engrenagem if codigo_engrenagem.strip() else None,
        z=z, mn=mn, angulo_pressao_graus=ang_pressao, angulo_helice_graus=ang_helice,
        do=do, d_ext=d_ext, d_raiz=d_raiz, raio_pe_dente=raio_pe, pr=pr, q=q,
        d_furo=d_furo, classe_ISO=classe_iso, x=x, sn=sn, largura_face=largura_face,
        d_inicio_chanfro=d_inicio_chanfro, material=material,
        dist_entre_mancais=dist_mancais, deslocamento=deslocamento, K_linha=k_linha,
        correcao_helice=corr_helice, Rz_raiz=rz_raiz, HB=hb, HRC=hrc,
        Rz_dente=rz_dente, recuo_cabeca=recuo_cabeca, d_inicio_recuo=d_inicio_recuo,
        crowning=crowning,
    )

    # Conversão de 0 para None apenas para as variáveis que possuem valor padrão no calculos.py
    campos_para_none = [
        "raio_pe_dente", "classe_ISO", "HB", "HRC", "Rz_raiz", "Rz_dente", 
        "dist_entre_mancais", "deslocamento", "K_linha"
    ]
    for campo in campos_para_none:
        if engrenagem.get(campo) == 0 or engrenagem.get(campo) == 0.0:
            engrenagem[campo] = None

    # Remove completamente as chaves que são None para o calculos.py usar os padrões dele!
    engrenagem_limpa = {k: v for k, v in engrenagem.items() if v is not None}

    return engrenagem_limpa

# =====================================================================
# ETAPA 1: ORIGEM DOS DADOS (BARRA LATERAL + TOPO)
# =====================================================================
st.sidebar.header("1. Origem dos Dados")
origem_dados = st.sidebar.radio(
    "Ponto de partida:",
    ["Começar do Zero (Em Branco)", "Importar do Banco de Engrenagens"],
)

g1_base, g2_base, sys_base = {}, {}, {}
dist_centros_base = 0.0
sufixo = "branco"

if origem_dados == "Importar do Banco de Engrenagens":
    if not ARQUIVO_BANCO.exists():
        st.error(f"Banco de dados não encontrado em: `{ARQUIVO_BANCO}`")
        st.stop()

    caixas = listar_caixas_disponiveis(ARQUIVO_BANCO)
    indice_padrao = caixas.index("G-85") if "G-85" in caixas else 0
    cx_sel = st.sidebar.selectbox("Caixa de Marchas:", caixas, index=indice_padrao)

    df_cx = carregar_aba(ARQUIVO_BANCO, cx_sel)
    marchas = df_cx[MAPA_COLUNAS["marcha"]].dropna().drop_duplicates().astype(str).tolist()
    ma_sel = st.sidebar.selectbox("Marcha:", marchas)

    try:
        df_pares = carregar_aba(ARQUIVO_BANCO, ABA_PARES)
        df_caso = df_cx[df_cx[MAPA_COLUNAS["marcha"]].astype(str) == str(ma_sel)]
        df_par_caso = df_pares[
            (df_pares[MAPA_COLUNAS_PARES["caixa"]].astype(str) == str(cx_sel))
            & (df_pares[MAPA_COLUNAS_PARES["marcha"]].astype(str) == str(ma_sel))
        ]

        with st.expander(f"🔍 Visualizar dados brutos da planilha ({cx_sel} — {ma_sel})"):
            st.markdown("**Engrenagens (Pinhão e Coroa):**")
            st.dataframe(df_caso, use_container_width=True)
            st.markdown("**Dados do Par e Sistema (Aba PARES):**")
            st.dataframe(df_par_caso, use_container_width=True)

        linha_pinhao = df_caso[df_caso[MAPA_COLUNAS["tipo"]] == 1].iloc[0]
        linha_coroa = df_caso[df_caso[MAPA_COLUNAS["tipo"]] == 2].iloc[0]
        linha_par = df_par_caso.iloc[0]

        g1_base = _montar_gear(linha_pinhao, MAPA_COLUNAS["gear"], "GEAR1")
        g2_base = _montar_gear(linha_coroa, MAPA_COLUNAS["gear"], "GEAR2")
        sys_base = _montar_system(linha_par)

        params_comp = {
            campo: (
                _valor_booleano(linha_par, coluna)
                if campo == "correcao_helice"
                else _valor(linha_par, coluna)
            )
            for campo, coluna in MAPA_COLUNAS_PARES.items()
            if campo not in {"caixa", "marcha", "distancia_entre_centros"}
        }
        g1_base.update(params_comp)
        g2_base.update(params_comp)
        dist_centros_base = _valor(linha_par, MAPA_COLUNAS["distancia_entre_centros"])
        sufixo = f"banco_{cx_sel}_{ma_sel}"

    except Exception as e:
        st.error(f"Erro ao carregar a marcha selecionada da planilha: {e}")


# =====================================================================
# ETAPA 2: PARÂMETROS DO PAR ENGRENADO (EDITÁVEIS)
# =====================================================================
st.subheader("1. Parâmetros do Par Engrenado e Sistema")
st.caption(
    "Você pode executar os cálculos diretamente com os valores carregados ou editar qualquer campo abaixo. "
    "Campos marcados com **`*`** são **obrigatórios**; passe o mouse sobre o ícone **`?`** de cada parâmetro para ver sua descrição e valor padrão."
)

with st.expander("📖 Dicionário Completo de Parâmetros e Regras (ISO 6336)"):
    st.markdown(
        """
        **Materiais disponíveis na biblioteca ISO 6336-5 (`material`):** `'20MnCr5'`, `'18CrNiMo7-6'`, `'42CrMo4'`, `'EN-GJS-600-3'`

        | Parâmetro | Status | Descrição e Comportamento Padrão |
        | :--- | :--- | :--- |
        | **`z`** | **Obrigatório (`*`)** | Número de dentes |
        | **`mn`** | **Obrigatório (`*`)** | Módulo normal (mm) |
        | **`angulo_pressao_graus`** | **Obrigatório (`*`)** | Ângulo de pressão normal (graus), normalmente 20° |
        | **`do`, `d_ext`, `d_raiz`** | **Obrigatórios (`*`)** | Diâmetros primitivo, externo (cabeça) e interno (raiz) em mm |
        | **`largura_face`** | **Obrigatório (`*`)** | Largura de face (mm) |
        | **`x` ou `sn`** | **Obrigatório 1 dos 2 (`*`)** | Coeficiente de deslocamento de perfil (`x`) ou espessura circular normal (`sn`, mm). Se ambos forem fornecidos, `x` prevalece; se `x=None`, `sn` é usada para calcular `x` |
        | **`angulo_helice_graus`** | Opcional | Se não fornecido, assume 0 (engrenagem de dentes retos) |
        | **`raio_pe_dente`** | Opcional | Se omitido, é aproximado por 0,4*mn |
        | **`d_inicio_chanfro`** | Opcional | Se não houver chanfro na cabeça do dente, deixe 0 |
        | **`HRC` / `HB`** | Opcionais | Unidade de dureza (HRC prevalece). Se omitido, usa 480HB (aprox. 50HRC) por padrão |
        | **`material`** | Opcional | Se omitido, usa o 20MnCr5 por padrão |
        | **`classe_ISO`** | Opcional | Se omitido, usa 9 por padrão |
        | **`d_furo`** | Opcional | Diâmetro do eixo em mm |
        | **`Rz_raiz`** | Opcional | Rugosidade média na raiz do dente em µm. Se omitido, usa 12,5µm |
        | **`Rz_dente`** | Opcional | Rugosidade média do flanco em µm. Se omitido, usa 2,5µm |
        | **`dist_entre_mancais`** | Opcional | Distância entre mancais em mm. Se omitido, usa 445,1mm |
        | **`deslocamento`** | Opcional | Distância entre o centro do entre mancais e o pinhão. Se omitido, usa 50,0mm |
        | **`K_linha`** | Opcional | Fator de montagem. Se omitido, usa -1 por padrão |
        | **`recuo_cabeca` / `d_inicio_recuo`** | Opcionais | Se não houver recuo de cabeça, deixe 0 |
        """
    )

aba_g1, aba_g2, aba_sys = st.tabs([
    "⚙️ Engrenagem 1 (Pinhão)",
    "⚙️ Engrenagem 2 (Coroa)",
    "⚡ Sistema e Montagem (SYSTEM)",
])

with aba_g1:
    gear1 = formulario_engrenagem("g1", g1_base, sufixo)

with aba_g2:
    gear2 = formulario_engrenagem("g2", g2_base, sufixo)

with aba_sys:
    st.markdown("##### Dados do Acionamento e Lubrificação")
    s1, s2, s3, s4 = st.columns(4)
    torque_nm = s1.number_input(
        "Torque Nominal (Nm) *", value=float(sys_base.get("torque_Nm", 0.0)), format="%.2f", key=f"sys_tq_{sufixo}",
        help="**[OBRIGATÓRIO no Ponto Único]** Torque da engrenagem motora (`torque_Nm`).",
    )
    rpm_nom = s2.number_input(
        "Rotação Nominal (rpm) *", value=float(sys_base.get("rpm", 0.0)), format="%.1f", key=f"sys_rpm_{sufixo}",
        help="**[OBRIGATÓRIO no Ponto Único]** Rotação da engrenagem motora em rpm (`rpm`).",
    )
    vida_ciclos = s3.number_input(
        "Vida Pinhão (ciclos)", value=float(sys_base.get("vida_ciclos_pinhao", 0.0)), format="%.3e", key=f"sys_vd_{sufixo}",
        help="**[OPCIONAL]** Vida em fadiga esperada do pinhão em ciclos. Se não informada, assume 3 milhões de ciclos (mínimo).",
    )
    visc_40 = s4.number_input(
        "Viscosidade a 40 °C (cSt)", value=float(sys_base.get("viscosidade_40", 0.0)), format="%.1f", key=f"sys_vsc_{sufixo}",
        help="**[OPCIONAL]** Viscosidade cinemática nominal do óleo a 40°C em cSt. Se não informado, assume 220cSt, padrão dos óleos SAE 50.",
    )

    s5, s6, s7, s8 = st.columns(4)
    k_a = s5.number_input(
        "Fator de Aplicação (K_A)", value=float(sys_base.get("K_A", 0.0)), format="%.2f", key=f"sys_ka_{sufixo}",
        help="**[OPCIONAL]** Fator de aplicação (recomendado 1,75). Se não informado, assume 1,75 por padrão, valor recomendado pela literatura (Mazzo) para choques intensos.",
    )
    k_gamma = s6.number_input(
        "Fator de Malha (K_gamma)", value=float(sys_base.get("K_gamma", 0.0)), format="%.2f", key=f"sys_kg_{sufixo}",
        help="**[OPCIONAL]** Fator de malha. Se não informado, assume 1,0 por padrão.",
    )
    fs_contato = s7.number_input(
        "FS Mínimo Contato", value=float(sys_base.get("FS_min_contato", 0.0)), format="%.2f", key=f"sys_fsc_{sufixo}",
        help="**[OPCIONAL]** Fator de segurança mínimo para contato. Se omitido, assume 1,0 por padrão.",
    )
    fs_flexao = s8.number_input(
        "FS Mínimo Flexão", value=float(sys_base.get("FS_min_flexao", 0.0)), format="%.2f", key=f"sys_fsf_{sufixo}",
        help="**[OPCIONAL]** Fator de segurança mínimo para flexão. Se omitido, assume 1,0 por padrão.",
    )

    st.markdown("##### Montagem do Par")
    dist_centros = st.number_input(
        "Distância entre Centros de Trabalho (mm)",
        value=float(dist_centros_base if dist_centros_base is not None else 0.0),
        format="%.3f",
        key=f"sys_dc_{sufixo}",
        help="**[OPCIONAL - Recomendado]** Distância entre eixos de trabalho (mm). Se omitido, é aproximado via x1 + x2.",
    )

    # Criação do dicionário do sistema com os dados brutos
    system_bruto = dict(
        torque_Nm=torque_nm, rpm=rpm_nom, vida_ciclos_pinhao=vida_ciclos,
        K_A=k_a, K_gamma=k_gamma, viscosidade_40=visc_40,
        FS_min_contato=fs_contato, FS_min_flexao=fs_flexao,
    )

    # Conversão de 0 para None para os fatores que têm valor padrão
    campos_sys_none = [
        "vida_ciclos_pinhao", "K_A", "K_gamma", "viscosidade_40", 
        "FS_min_contato", "FS_min_flexao"
    ]
    for campo in campos_sys_none:
        if system_bruto.get(campo) == 0 or system_bruto.get(campo) == 0.0:
            system_bruto[campo] = None
    
    # Remove as chaves None para forçar o calculos.py a usar os padrões
    system = {k: v for k, v in system_bruto.items() if v is not None}

    # Tratamento da distância entre centros (pode ser enviada como None)
    if dist_centros == 0 or dist_centros == 0.0:
        dist_centros = None

# =====================================================================
# ETAPA 3: ESCOLHA DA ANÁLISE (PONTO ÚNICO OU CURVA DE TORQUE)
# =====================================================================
st.divider()
st.subheader("2. Modo de Execução")

tipo_analise = st.radio(
    "Selecione o tipo de cálculo que deseja rodar para o par acima:",
    ["Ponto Único de Operação", "Curva de Torque do Motor"],
    horizontal=True,
)

# ---------------------------------------------------------------------
# OPÇÃO A: PONTO ÚNICO DE OPERAÇÃO
# ---------------------------------------------------------------------
# ---------------------------------------------------------------------
# OPÇÃO A: PONTO ÚNICO DE OPERAÇÃO
# ---------------------------------------------------------------------
if tipo_analise == "Ponto Único de Operação":
    if st.button("Executar Dimensionamento (Ponto Único)", type="primary"):
        try:
            buffer_saida = io.StringIO()
            with redirect_stdout(buffer_saida):
                executar_calculos(gear1, gear2, system, dist_centros, verbose=True)
            texto_terminal = buffer_saida.getvalue()

            st.success("Cálculos concluídos com sucesso!")
            st.subheader("📋 Relatório de Saída")
            
            pdf_bytes = criar_pdf_relatorio(texto_terminal)
            st.download_button(
                label="📄 Baixar Relatório Completo (.pdf)",
                data=pdf_bytes,
                file_name="relatorio_iso6336.pdf",
                mime="application/pdf",
                type="secondary"
            )

            # Exibição na tela
            st.code(texto_terminal, language="text")
            
        except Exception as erro:
            st.error(f"Erro durante o cálculo: {erro}")

# ---------------------------------------------------------------------
# OPÇÃO B: CURVA DE TORQUE DO MOTOR
# ---------------------------------------------------------------------
else:
    st.write("Edite os pontos de **RPM** e **Torque (Nm)** abaixo (use o sinal `+` na base da tabela para adicionar linhas):")

    df_curva_padrao = pd.DataFrame({
        "RPM": np.linspace(800, 2600, 10),
        "Torque (Nm)": [480.0, 550.0, 580.0, 580.0, 580.0, 570.0, 530.0, 500.0, 425.0, 300.0],
    })

    col_tabela, col_vazia = st.columns([1, 2])
    with col_tabela:
        df_curva = st.data_editor(
            df_curva_padrao,
            num_rows="dynamic",
            use_container_width=True,
            hide_index=True,
            key="editor_curva_torque",
        )

    if st.button("Executar Análise da Curva de Torque", type="primary"):
        try:
            df_limpo = df_curva.dropna(subset=["RPM", "Torque (Nm)"])
            if df_limpo.empty:
                raise ValueError("Insira pelo menos um ponto de RPM e Torque na tabela.")

            rpm_arr = df_limpo["RPM"].to_numpy(dtype=float)
            torque_arr = df_limpo["Torque (Nm)"].to_numpy(dtype=float)

            # O interceptador de texto continua aqui para capturar os prints da sua função
            buffer_saida = io.StringIO()
            with redirect_stdout(buffer_saida):
                # Olha como fica simples! Uma linha chama todo o seu arquivo externo:
                fig, aprovado_geral, geral_status = analisar_curva(
                    gear1.copy(), gear2.copy(), system.copy(), dist_centros, rpm_arr, torque_arr
                )
            texto_resumo = buffer_saida.getvalue()

            if aprovado_geral:
                st.success(f"**RESULTADO FINAL: {geral_status}** em todos os pontos da curva!")
            else:
                st.error(f"**RESULTADO FINAL: {geral_status}** — Verifique os pontos críticos no resumo abaixo.")

            # ==========================================
            # ÁREA DE DOWNLOADS (TEXTO E GRÁFICOS)
            # ==========================================
            st.markdown("### 📥 Exportar Resultados")
            col_btn1, col_btn2 = st.columns(2)
            
            with col_btn1:
                pdf_resumo_bytes = criar_pdf_relatorio(texto_resumo)
                st.download_button(
                    label="📄 Baixar Resumo (.pdf)", data=pdf_resumo_bytes,
                    file_name="resumo_curva_torque.pdf", mime="application/pdf", use_container_width=True
                )
                
            with col_btn2:
                buf_fig = io.BytesIO()
                fig.savefig(buf_fig, format="pdf", bbox_inches="tight")
                st.download_button(
                    label="📉 Baixar Gráficos (.pdf)", data=buf_fig.getvalue(),
                    file_name="graficos_curva_torque.pdf", mime="application/pdf", use_container_width=True
                )
            # ==========================================

            st.subheader("📈 Gráficos de Desempenho")
            st.pyplot(fig)

            st.subheader("📋 Resumo e Critérios de Aprovação")
            st.code(texto_resumo, language="text")

        except Exception as erro:
            st.error(f"Erro ao processar a curva de torque: {erro}")

st.markdown("---")
st.markdown(
    "<div style='text-align: center; color: gray;'>Desenvolvido por Estêvão Lusardo</div>",
    unsafe_allow_html=True,
)