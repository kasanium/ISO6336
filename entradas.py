"""
ARQUIVO DE ENTRADA DE DADOS - ISO 6336 Engrenagens
Importa e executa a função principal de cálculo.
"""

from calculos import executar_calculos

# ============================================================================
# MATERIAIS DISPONIVEIS NA BIBLIOTECA DE MATERIAIS ISO 6336-5 (material):
# ============================================================================
# Use exatamente um dos nomes abaixo no campo material:
#
# '20MnCr5'
# '18CrNiMo7-6'
# '42CrMo4'
# 'EN-GJS-600-3'
# ============================================================================

# --- PARAMETROS DAS ENGRENAGENS ---
# z          : numero de dentes
# mn         : modulo normal (mm)
# angulo_pressao_graus: angulo de pressao normal (graus), normalmente 20
# angulo_helice_graus   : angulo de helice (graus); use 0 para dentes retos
# do          : diametro primitivo (mm)
# d_ext         : diametro externo ou de cabeca (mm)
# d_raiz         : diametro interno ou de raiz (mm)
# raio_pe_dente     : raio de arredondamento do pe do dente (mm)
# pr         : protuberancia da ferramenta (mm); use 0 se nao houver
# q          : parametro de rebaixo (undercut); use 0 se nao houver
# d_furo     : diametro do furo (mm); use 0 se a engrenagem for fixa no eixo
# classe_ISO  : classe de tolerancia ISO
# material   : nome do material na biblioteca ISO 6336-5
# x          : coeficiente de deslocamento de perfil; informe x ou sn
# sn         : espessura circular normal no diametro primitivo (mm);
#              usada para calcular x quando x=None
# largura_face          : largura de face (mm)
# d_inicio_chanfro        : diametro de cabeca utilizavel (mm), ate o inicio do chanfro;
#              quando None, o calculo usa d_ext
# dist_entre_mancais     : distancia entre mancais (mm)
# deslocamento   : deslocamento do centro entre mancais (mm)
# K_linha   : fator de montagem da engrenagem
# Rz_raiz    : rugosidade media na raiz do dente (um)
# HRC        : dureza Rockwell C; informe HRC ou HB
# HB         : dureza Brinell; se HRC e HB forem informados, HRC prevalece
# Rz_dente   : rugosidade media dos flancos (um)
# recuo_cabeca    : recuo de cabeca (um)
# d_inicio_recuo       : diametro de inicio do recuo de cabeca (mm)
# crowning     : crowning longitudinal (um)
#
# Dos campos x e sn, apenas um deve ser informado. Se ambos forem
# fornecidos, o calculo utilizara o valor de x. Se angulo_helice_graus, raio_pe_dente, pr,
# q, d_furo, classe_ISO, material, d_inicio_chanfro, HB e os demais campos opcionais
# forem omitidos, o calculo utilizara os valores padrão do arquivo calculos.py.

# --- ENGRENAGEM 1 (PINHAO) ---
GEAR1 = dict(
    z=33, mn=3, angulo_pressao_graus=17.5, angulo_helice_graus=21,
    do=105.996, d_ext=116.4, d_raiz=97.7, raio_pe_dente=1.3,
    pr=0.0, q=0.0, d_furo=30.0, classe_ISO=6,
    x=0.3143, sn=None, largura_face=32.8, d_inicio_chanfro=115.6,
    material="20MnCr5", dist_entre_mancais=250, deslocamento=6.56,
    K_linha=-1, Rz_raiz=20.0,
    HB=None, HRC=60.0, Rz_dente=4.8,
    recuo_cabeca=0.0, d_inicio_recuo=0.0, crowning=0.0,
)

# --- ENGRENAGEM 2 (COROA) ---
GEAR2 = dict(
    z=47, mn=3, angulo_pressao_graus=17.5, angulo_helice_graus=21,
    do=151.031, d_ext=160.5, d_raiz=142.4, raio_pe_dente=1.5,
    pr=0.0, q=0.0, d_furo=40.0, classe_ISO=6,
    x=0.1309, sn=None, largura_face=34.6, d_inicio_chanfro=159.9,
    material="20MnCr5", dist_entre_mancais=250, deslocamento=6.56,
    K_linha=-1, Rz_raiz=20.0,
    HB=None, HRC=60.0, Rz_dente=4.8,
    recuo_cabeca=0.0, d_inicio_recuo=0.0, crowning=0.0,
)

# --- DADOS DO ACIONAMENTO (MOTOR) ---
SYSTEM = dict(
    torque_Nm=580.0,  # Torque da engrenagem motora
    rpm=1400.0,       # Rotacao da engrenagem motora (rpm)
    vida_ciclos_pinhao=1.68e9,  # Vida em fadiga esperada do pinhao (em ciclos)
    K_A=1.25,         # Fator de aplicacao (recomendado 1,75)
    K_gamma=1.0,      # Fator de distribuicao de carga na malha (1,0 para engrenagem simples)
    viscosidade_40=220.0,      # Viscosidade cinematica nominal do oleo a 40 graus C (cSt)
    FS_min_contato=1.0,      # Fator de seguranca minimo para contato
    FS_min_flexao=1.4,       # Fator de seguranca minimo exigido para o pe do dente
)

# Distancia entre eixos de TRABALHO (mounting/operating center distance), mm.
# Se voce tiver esse valor de projeto (recomendado), informe aqui - e mais
# confiavel do que derivar via x1+x2, que e so uma aproximacao teorica.
DISTANCIA_ENTRE_CENTROS = 130.0


if __name__ == "__main__":
    executar_calculos(GEAR1, GEAR2, SYSTEM, DISTANCIA_ENTRE_CENTROS)
