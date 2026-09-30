"""Painel de selecao de casos do banco de engrenagens."""

from pathlib import Path

import pandas as pd

from calculos import executar_calculos


ARQUIVO_BANCO = Path(__file__).with_name("banco_de_engrenagens.xlsx")
CAIXA_ALVO = "G-85"  # Nome da aba da caixa de marchas no banco.
MARCHA_ALVO = None  # Ex.: "3a_marcha", ou deixe None para escolher no terminal.
ABA_PARES = "PARES"  # Uma linha por par de engrenagens.


# Mapeamento entre os nomes esperados pelo simulador e as colunas das abas de
# engrenagens. O material deve ser mantido unicamente na coluna `material`.
MAPA_COLUNAS = {
    "marcha": "marcha",
    "tipo": "tipo",
    "gear": {
        "codigo_engrenagem": "codigo_engrenagem",
        "z": "z (dentes)",
        "do": "do (mm)",
        "d_ext": "d_ext (mm)",
        "d_raiz": "d_raiz (mm)",
        "raio_pe_dente": "raio_pe_dente (mm)",
        "pr": "pr (mm)",
        "q": "q (mm)",
        "d_furo": "d_furo (mm)",
        "classe_ISO": "classe_ISO",
        "material": "material",
        "x": "x",
        "sn": "sn (mm)",
        "largura_face": "largura_face (mm)",
        "d_inicio_chanfro": "d_inicio_chanfro (mm)",
        "Rz_raiz": "Rz_raiz (um)",
        "HRC": "HRC",
        "HB": "HB",
        "Rz_dente": "Rz_dente (um)",
        "recuo_cabeca": "recuo_cabeca (um)",
        "d_inicio_recuo": "d_inicio_recuo (mm)",
        "crowning": "crowning (um)",
    },
    "system": {
        "torque_Nm": "torque (Nm)",
        "rpm": "rpm (rpm)",
        "vida_ciclos_pinhao": "vida_ciclos_pinhao (ciclos)",
        "K_A": "K_A",
        "K_gamma": "K_gamma",
        "viscosidade_40": "viscosidade_40 (cSt)",
        "FS_min_contato": "FS_min_contato",
        "FS_min_flexao": "FS_min_flexao",
    },
    "distancia_entre_centros": "distancia_entre_centros (mm)",
}

MAPA_COLUNAS_PARES = {
    "caixa": "caixa",
    "marcha": "marcha",
    "mn": "mn (mm)",
    "angulo_pressao_graus": "angulo_pressao_graus",
    "angulo_helice_graus": "angulo_helice_graus",
    "dist_entre_mancais": "dist_entre_mancais (mm)",
    "deslocamento": "deslocamento (mm)",
    "K_linha": "K_linha",
    "correcao_helice": "correcao_helice",
    "distancia_entre_centros": "distancia_entre_centros (mm)",
}


# Campos sem valor padrão no construtor de GearGeometry.
CAMPOS_GEAR_OBRIGATORIOS = {
    "z",
    "do",
    "d_ext",
    "d_raiz",
    "largura_face",
}



def _valor(linha: pd.Series, coluna: str):
    """Retorna um valor da linha, convertendo NaN em None."""
    valor = linha[coluna]
    return None if pd.isna(valor) else valor


def _valor_booleano(linha: pd.Series, coluna: str) -> bool:
    valor = _valor(linha, coluna)
    if isinstance(valor, bool):
        return valor
    if isinstance(valor, str):
        valor_normalizado = valor.strip().casefold()
        if valor_normalizado == "sim":
            return True
        if valor_normalizado == "não" or valor_normalizado == "nao":
            return False
    raise ValueError(
        f"Valor inválido para {coluna!r}: informe 'Sim' ou 'Não'."
    )



def _montar_gear(linha: pd.Series, mapa: dict, nome: str) -> dict:
    campos = {
        campo: _valor(linha, coluna)
        for campo, coluna in mapa.items()
        if coluna in linha.index
    }
    if campos.get("d_inicio_chanfro") == 0:
        campos["d_inicio_chanfro"] = None
    ausentes = [
        campo for campo in CAMPOS_GEAR_OBRIGATORIOS
        if campos.get(campo) is None
    ]
    if campos.get("x") is None and campos.get("sn") is None:
        ausentes.extend(["x ou sn"])
    if ausentes:
        raise ValueError(
            f"Dados obrigatorios ausentes para {nome}: {', '.join(ausentes)}"
        )
    return {
        campo: valor
        for campo, valor in campos.items()
        if valor is not None
    }


def _selecionar_linhas(df: pd.DataFrame, marcha_alvo) -> tuple[pd.Series, pd.Series]:
    coluna_marcha = MAPA_COLUNAS["marcha"]
    coluna_tipo = MAPA_COLUNAS["tipo"]
    marchas = df[coluna_marcha].dropna().drop_duplicates().tolist()
    print("Marchas disponiveis:")
    for marcha in marchas:
        print(f"  - {marcha}")

    if marcha_alvo is None:
        marcha_alvo = input("\nInforme a marcha a executar: ").strip()

    df_caso = df[df[coluna_marcha].astype(str) == str(marcha_alvo)]
    if len(df_caso) != 2:
        raise ValueError(
            f"A marcha {marcha_alvo!r} deve possuir exatamente 2 linhas; "
            f"foram encontradas {len(df_caso)}."
        )

    linhas_pinhao = df_caso[df_caso[coluna_tipo] == 1]
    linhas_coroa = df_caso[df_caso[coluna_tipo] == 2]
    if len(linhas_pinhao) != 1 or len(linhas_coroa) != 1:
        raise ValueError(
            f"A marcha {marcha_alvo!r} deve possuir uma linha tipo 1 "
            f"(pinhao) e uma linha tipo 2 (coroa)."
        )
    return linhas_pinhao.iloc[0], linhas_coroa.iloc[0]


def _montar_system(linha: pd.Series) -> dict:
    return {
        campo: _valor(linha, coluna)
        for campo, coluna in MAPA_COLUNAS["system"].items()
    }


def _selecionar_par(df: pd.DataFrame, marcha_alvo) -> pd.Series:
    """Seleciona a unica linha do par na aba PARES."""
    df_caixa = df[
        df[MAPA_COLUNAS_PARES["caixa"]].astype(str) == str(CAIXA_ALVO)
    ]
    if marcha_alvo is None:
        marchas = (
            df_caixa[MAPA_COLUNAS_PARES["marcha"]]
            .dropna()
            .drop_duplicates()
            .tolist()
        )
        if not marchas:
            raise ValueError(f"Nenhum par encontrado para a caixa {CAIXA_ALVO!r}.")
        print("Marchas disponiveis:")
        for marcha in marchas:
            print(f"  - {marcha}")
        marcha_alvo = input("\nInforme a marcha a executar: ").strip()

    linhas = df_caixa[
        df_caixa[MAPA_COLUNAS_PARES["marcha"]].astype(str)
        == str(marcha_alvo)
    ]
    if len(linhas) != 1:
        raise ValueError(
            f"A aba {ABA_PARES!r} deve possuir exatamente uma linha para "
            f"{CAIXA_ALVO!r} / {marcha_alvo!r}; foram encontradas {len(linhas)}."
        )
    return linhas.iloc[0]


def main() -> None:
    if not ARQUIVO_BANCO.exists():
        raise FileNotFoundError(
            f"Banco de dados nao encontrado: {ARQUIVO_BANCO}"
        )

    try:
        df = pd.read_excel(ARQUIVO_BANCO, sheet_name=CAIXA_ALVO)
    except ValueError as exc:
        raise ValueError(
            f"A aba da caixa {CAIXA_ALVO!r} nao existe no banco de engrenagens."
        ) from exc
    colunas_necessarias = {
        MAPA_COLUNAS["marcha"],
        MAPA_COLUNAS["tipo"],
        *{
            MAPA_COLUNAS["gear"][campo]
            for campo in CAMPOS_GEAR_OBRIGATORIOS
        },
    }
    colunas_ausentes = sorted(colunas_necessarias - set(df.columns))
    if colunas_ausentes:
        raise KeyError(
            f"Colunas ausentes na aba {CAIXA_ALVO!r}: "
            + ", ".join(colunas_ausentes)
        )

    linha_pinhao, linha_coroa = _selecionar_linhas(df, MARCHA_ALVO)
    gear1 = _montar_gear(linha_pinhao, MAPA_COLUNAS["gear"], "GEAR1")
    gear2 = _montar_gear(linha_coroa, MAPA_COLUNAS["gear"], "GEAR2")

    try:
        df_pares = pd.read_excel(ARQUIVO_BANCO, sheet_name=ABA_PARES)
    except ValueError as exc:
        raise ValueError(
            f"A aba {ABA_PARES!r} deve conter os dados unicos de cada par."
        ) from exc

    colunas_par = {
        *MAPA_COLUNAS_PARES.values(),
        *MAPA_COLUNAS["system"].values(),
    }
    colunas_ausentes = sorted(colunas_par - set(df_pares.columns))
    if colunas_ausentes:
        raise KeyError(
            f"Colunas ausentes na aba {ABA_PARES!r}: "
            + ", ".join(colunas_ausentes)
        )

    marcha_selecionada = (
        MARCHA_ALVO
        if MARCHA_ALVO is not None
        else linha_pinhao[MAPA_COLUNAS["marcha"]]
    )
    linha_par = _selecionar_par(df_pares, marcha_selecionada)
    system = _montar_system(linha_par)
    parametros_compartilhados = {
        campo: (
            _valor_booleano(linha_par, coluna)
            if campo == "correcao_helice"
            else _valor(linha_par, coluna)
        )
        for campo, coluna in MAPA_COLUNAS_PARES.items()
        if campo not in {"caixa", "marcha", "distancia_entre_centros"}
    }
    for gear in (gear1, gear2):
        gear.update(parametros_compartilhados)
    distancia_entre_centros = _valor(
        linha_par, MAPA_COLUNAS["distancia_entre_centros"]
    )

    executar_calculos(
        gear1, gear2, system, distancia_entre_centros, verbose=True
    )


if __name__ == "__main__":
    main()
