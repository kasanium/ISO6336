"""
ISO 6336-3 - Calculo do fator de forma do dente YF (metodo B - 
engrenagem virtual / geracao)
-- Versao simplificada para ENGRENAGENS EXTERNAS --

"""

import math
from dataclasses import dataclass, field
from biblioteca_de_materiais import get_material_properties

# ============================================================================
# Estruturas de dados
# ============================================================================

@dataclass
class GearGeometry:
    """Dados geometricos de uma engrenagem EXTERNA."""
    z: int                      # numero de dentes
    mn: float                   # modulo normal (mm)
    angulo_pressao_graus: float          # angulo de pressao normal (graus), tipicamente 20
    do: float                    # diametro primitivo (mm)
    d_ext: float                   # diametro externo / de cabeca (mm)
    d_raiz: float                   # diametro interno / de raiz (mm)
    largura_face: float                    # largura de face (mm)
    codigo_engrenagem: str = None  # codigo da engrenagem na planilha
    angulo_helice_graus: float = 0.0       # angulo de helice (graus), 0 para dentes retos
    raio_pe_dente: float = None        # raio de arredondamento do pe do dente (mm)
    pr: float = 0.0             # protuberancia da ferramenta (mm), 0 se nao houver
    q: float = 0.0              # parametro de rebaixo (mm) (undercut), 0 se nao houver
    d_furo: float = 50.0        # diametro do furo (mm)
    classe_ISO: int = 9          # classe de tolerancia ISO
    material: str = "20MnCr5"   # nome do material na biblioteca ISO 6336-5
    x: float = None             # coeficiente de deslocamento de perfil 
    sn: float = None            # espessura circular NORMAL no diametro de
                                # referencia/primitivo (mm)
    d_inicio_chanfro: float = None           # diametro de cabeca UTILIZAVEL (inicio do chanfro,
                                # se houver)
                                # Se None, usa-se `d_ext` (diametro externo total).
    mat_type: str = field(init=False)       # tipo de material
    sigma_Hlim: float = field(init=False)   # tensão limite de contato
    sigma_Flim: float = field(init=False)   # tensão limite de flexao
    f_pb: float = None          # desvio de passo base de fabricacao (um)
    f_fa: float = None          # desvio de forma de perfil (um)
    f_Hb: float = None          # desvio de inclinacao da helice (um)
    dist_entre_mancais: float = 445.1       # distancia entre mancais (mm)
    deslocamento: float = 50.0      # deslocamento do centro entre mancais (mm)
    K_linha: float = -1        # fator de montagem da engrenagem
    Rz_raiz: float = 12.5       # rugosidade media na raiz do dente (um)
    HRC: float = None            # dureza Rockwell C
    HB: float = 480.0           # dureza Brinell - Definir apenas um valor de dureza
                                 # Se ambos forem fornecidos, HRC sera usado para calcular HB.
    Rz_dente: float = 2.5        # rugosidade media dos flancos (um)
    recuo_cabeca: float = 0.0         # recuo de cabeca (um)
    d_inicio_recuo: float = 0.0            # diametro de inicio do recuo de cabeca (mm)
    crowning: float = 0.0          # crowning longitudinal (um)
    correcao_helice: bool = False  # indica se ha correcao de inclinacao da helice
    E_modulus: float = field(init=False)
    nu_poisson: float = field(init=False)
    Y_NT: float = field(init=False)       # fator de vida util para flexao
    Y_drelT: float = field(init=False)    # fator de sensibilidade ao entalhe

    def __post_init__(self):
        if self.raio_pe_dente is None or self.raio_pe_dente == 0.0:
            self.raio_pe_dente = 0.4 * self.mn
        if self.d_inicio_chanfro is None:
            self.d_inicio_chanfro = self.d_ext
        if self.dist_entre_mancais == 0.0:
            self.dist_entre_mancais = 445.1

        material = get_material_properties(self.material)
        self.mat_type = material["mat_type"]
        self.sigma_Hlim = material["sigma_Hlim"]
        self.sigma_Flim = material["sigma_Flim"]
        self.E_modulus = material["E"]
        self.nu_poisson = material["nu"]

        if self.HRC is not None:
            if not 20.0 <= self.HRC <= 70.0:
                raise ValueError("HRC deve estar entre 20 e 70 para a conversao aproximada.")
            self.HB = 10.0 * self.HRC + 100.0
        elif self.HB is None and self.HRC is None:
            raise ValueError("E necessario fornecer a dureza HB ou HRC.")

        if self.x is None:
            if self.sn is None:
                raise ValueError("Informe x ou sn ")
            alpha_n = math.radians(self.angulo_pressao_graus)
            self.x = (self.sn / self.mn - math.pi / 2.0) / (2.0 * math.tan(alpha_n))

        # --- Cálculo Automático de Tolerâncias (ISO 1328-1:2013, Seção 5) ---
        if self.f_pb is None or self.f_fa is None or self.f_Hb is None:
            # Fator de escala: (sqrt(2))^(A-5)
            escala = math.sqrt(2.0) ** (self.classe_ISO - 5.0)
            b_calc = self.largura_face if self.largura_face is not None else 10.0
            
            # Eq 5: Tolerância de passo simples (f_pT)
            f_pT = (0.001 * self.do + 0.4 * self.mn + 5.0) * escala
            
            # Eq 8: Tolerância de forma de perfil (f_faT)
            f_faT = (0.55 * self.mn + 5.0) * escala
            
            # Eq 10: Tolerância de inclinação d_ext hélice (f_HbT)
            f_HbT = (0.05 * math.sqrt(self.do) + 0.35 * math.sqrt(b_calc) + 4.0) * escala
            
            if self.f_pb is None: 
                self.f_pb = round_iso1328(f_pT)
            if self.f_fa is None: 
                self.f_fa = round_iso1328(f_faT)
            if self.f_Hb is None: 
                self.f_Hb = round_iso1328(f_HbT)

    @property
    def hfP(self) -> float:
        """Dedendo da ferramenta geradora (mm), derivado do diametro de raiz:
        d_raiz = do - 2*mn*(hfP/mn - x)  =>  hfP = (do - d_raiz)/2 + x*mn
        """
        return (self.do - self.d_raiz) / 2.0 + (self.x * self.mn)


@dataclass
class ToothFormResult:
    """Resultados intermediarios e finais do calculo de YF."""
    zn: float
    beta_b_deg: float
    dn: float
    dbn: float
    dan: float
    den: float
    epsilon_alpha_n: float
    alpha_en_deg: float
    gamma_e_deg: float
    alpha_Fen_deg: float
    E: float
    G: float
    H: float
    theta_deg: float
    sFn: float
    rho_F: float
    hFe: float
    YF: float
    YF_final: float
    YS: float
    Y_beta: float
    YB: float
    YDT: float

# ============================================================================
# Categorias de Materiais (Secao 13 da ISO 6336-2)
# ============================================================================

SURFACE_HARDENED = {"Eh", "IF", "NT(nitr.)", "NV(nitr.)", "NV(nitrocar.)"}
THROUGH_HARDENED = {"V", "V(cast)", "St", "St(cast)", "GG", "GTS(perl.)"}
DUCTILE_IRON = {"GGG(perl., bai.)", "GGG(ferr.)"}

# ============================================================================
# Funcoes auxiliares
# ============================================================================

def _inv(alpha_rad: float) -> float:
    """Funcao involuta: inv(a) = tan(a) - a"""
    return math.tan(alpha_rad) - alpha_rad


def compute_san(gear) -> float:
    """Calcula a espessura normal no inicio do chanfro (san) para o limite da AGMA."""
    alfan = math.radians(gear.angulo_pressao_graus)
    beta = math.radians(gear.angulo_helice_graus)
    d_ativo = gear.d_inicio_chanfro or gear.d_ext

    # Perfil transversal
    alfat = math.atan(math.tan(alfan) / math.cos(beta))
    db = gear.do * math.cos(alfat)

    if db >= d_ativo:
        return 0.0

    alfaat = math.acos(db / d_ativo)
    inv_alfat = math.tan(alfat) - alfat
    inv_alfaat = math.tan(alfaat) - alfaat

    # Espessura no diametro primitivo (normal e depois transversal)
    sn = (math.pi * gear.mn / 2.0) + (2.0 * gear.x * gear.mn * math.tan(alfan))
    st = sn / math.cos(beta)

    # Espessura transversal no inicio do chanfro
    sat = d_ativo * ((st / gear.do) + inv_alfat - inv_alfaat)

    # Angulo de helice no inicio do chanfro e espessura normal
    beta_a = math.atan(math.tan(beta) * (d_ativo / gear.do))
    return sat * math.cos(beta_a)


def round_iso1328(val: float) -> float:
    """Arredondamento normativo conforme Secao 5.2.3 da ISO 1328-1:2013.
    
    Aplicam-se regras diferentes de arredondamento conforme a grandeza do valor:
    - Se val > 10.0: arredonda para inteiro
    - Se 5.0 <= val <= 10.0: arredonda para multiplo de 0.5
    - Se val < 5.0: arredonda para uma casa decimal
    """
    if val > 10.0:
        return float(round(val))
    elif 5.0 <= val <= 10.0:
        return float(round(val * 2.0) / 2.0)
    else:
        return float(round(val, 1))


# ----------------------------------------------------------------------
# 6.2.2 - Parametros da engrenagem virtual
# ----------------------------------------------------------------------

def virtual_gear_params(g: GearGeometry, epsilon_alpha: float) -> dict:
    """Calcula os parametros da engrenagem cilindrica reta equivalente (virtual).
    epsilon_alpha vem da ISO 21771). """
    alpha_n = math.radians(g.angulo_pressao_graus)
    beta = math.radians(g.angulo_helice_graus)
    mn = g.mn
    z = g.z

    beta_b = math.asin(math.sin(beta) * math.cos(alpha_n))
    zn = z / (math.cos(beta_b) ** 2 * math.cos(beta))
    epsilon_alpha_n = epsilon_alpha / (math.cos(beta_b) ** 2)
    dn = mn * zn
    do = g.do
    d_ativo = g.d_inicio_chanfro or g.d_ext
    pbn = math.pi * mn * math.cos(alpha_n)
    dbn = dn * math.cos(alpha_n)
    dan = dn + d_ativo - do
    den = 2.0 * math.sqrt(
        (
            math.sqrt((dan / 2.0) ** 2 - (dbn / 2.0) ** 2)
            - (math.pi * do * math.cos(beta) * math.cos(alpha_n) / z) * (epsilon_alpha_n - 1.0)
        ) ** 2
        + (dbn / 2.0) ** 2
    )

    return dict(
        beta_b=beta_b, zn=zn, epsilon_alpha_n=epsilon_alpha_n,
        dn=dn, pbn=pbn, dbn=dbn, dan=dan, den=den,
    )


def _alpha_en(dbn: float, den: float) -> float:
    """arccos(dbn/den)"""
    return math.acos(dbn / den)


def _gamma_e(x: float, zn: float, alpha_n_rad: float, alpha_en: float) -> float:
    return (0.5 * math.pi + 2.0 * math.tan(alpha_n_rad) * x) / zn + _inv(alpha_n_rad) - _inv(alpha_en)


def _alpha_Fen(alpha_en: float, gamma_e: float) -> float:
    return alpha_en - gamma_e

# ----------------------------------------------------------------------
# 6.2.1 - E, G, H, theta
# ----------------------------------------------------------------------

def _compute_E(mn: float, hfP: float, alpha_n_rad: float, spr: float,
                raio_pe_dente: float) -> float:
    return (
        (math.pi / 4.0) * mn
        - hfP * math.tan(alpha_n_rad)
        + spr / math.cos(alpha_n_rad)
        - (1.0 - math.sin(alpha_n_rad)) * raio_pe_dente / math.cos(alpha_n_rad)
    )


def _solve_theta(G: float, zn: float, H: float,
                   tol: float = 1e-12, max_iter: int = 200) -> float:
    """Resolve theta = (2G/zn)*tan(theta) - H  (equacao implicita)
    via Newton-Raphson: f(theta) = theta - (2G/zn)*tan(theta) + H = 0
    """
    k = 2.0 * G / zn
    theta = math.pi / 6.0 # chute inicial (30 graus)
    for _ in range(max_iter):
        tan_t = math.tan(theta)
        f = theta - k * tan_t + H
        fp = 1.0 - k * (1.0 + tan_t ** 2)  # f'(theta) = 1 - k*sec^2(theta)
        if abs(fp) < 1e-14:
            fp = 1e-14
        step = f / fp
        theta_new = theta - step
        if abs(theta_new - theta) < tol:
            return theta_new
        theta = theta_new
    raise RuntimeError("Solver de theta nao convergiu - verifique os dados de entrada")


# ----------------------------------------------------------------------
# item a) sFn, item largura_face) rhoF, item c) hFe
# ----------------------------------------------------------------------

def _sFn_over_mn(zn: float, theta: float, G: float, raio_pe_dente_mn: float) -> float:
    return zn * math.sin(math.pi / 3.0 - theta) + math.sqrt(3.0) * (G / math.cos(theta) - raio_pe_dente_mn)


def _rhoF_over_mn(raio_pe_dente_mn: float, G: float, theta: float, zn: float) -> float:
    return raio_pe_dente_mn + (2.0 * G ** 2) / (
        math.cos(theta) * (zn * math.cos(theta) ** 2 - 2.0 * G)
    )


def _hFe_external(mn: float, gamma_e: float, alpha_Fen: float, den: float,
                    zn: float, theta: float, G: float, raio_pe_dente_mn: float) -> float:
    """
    hFe/mn = 0.5*[(cos ge - sin ge * tan aFen)*den/mn - zn*cos(pi/3-theta)
                  - (G/cos(theta) - raio_pe_dente/mn)]
    """
    term = (math.cos(gamma_e) - math.sin(gamma_e) * math.tan(alpha_Fen)) * (den / mn)
    term -= zn * math.cos(math.pi / 3.0 - theta)
    term -= (G / math.cos(theta) - raio_pe_dente_mn)
    return 0.5 * mn * term

def _compute_YS(sFn: float, hFe: float, rho_F: float) -> float:
    """
    Calcula o Fator de correção de tensão YS.
    """
    L = sFn / hFe 
    qs = sFn / (2.0 * rho_F) 
    expoente = 1.0 / (1.21 + (2.3 / L))
    YS = (1.2 + 0.13 * L) * (qs ** expoente)
    return YS


# ----------------------------------------------------------------------
# Grau de recobrimento transversal (ISO 21771):
# ----------------------------------------------------------------------

def transverse_contact_ratio(z1: int, z2: int, mn: float, angulo_pressao_graus: float,
                                angulo_helice_graus: float, d_inicio_chanfro1: float, d_inicio_chanfro2: float,
                                x1_nominal: float = None, x2_nominal: float = None,
                                aw: float = None) -> float:
    """Calcula o grau de recobrimento de perfil TRANSVERSAL (epsilon_alpha)
    usando as formulas da ISO 21771:

        eps_alpha = g_alpha / p_et
        p_et      = pi * db / |z|
        db        = |z| * mn / sqrt(tan(alpha_n)^2 + cos(beta)^2)
        alpha_wt  = arccos[|z1+z2| * (mn*cos(alpha_t) / (2*aw*cos(beta)))]
        g_alpha   = 0.5*[sqrt(d_inicio_chanfro1^2-db1^2) + sign(z2)*(sqrt(d_inicio_chanfro2^2-db2^2) - 2*aw*sin(alpha_wt))]

    Se aw=None, ele e estimado via a equacao classica:
        inv(alpha_wt) = 2*(x1+x2)/(z1+z2)*tan(alpha_n) + inv(alpha_t)
    (nesse caso x1_nominal e x2_nominal se tornam obrigatorios).
    """
    alpha_n = math.radians(angulo_pressao_graus)
    beta = math.radians(angulo_helice_graus)
    alpha_t = math.atan(math.tan(alpha_n) / math.cos(beta))

    if aw is None:
        if x1_nominal is None or x2_nominal is None:
            raise ValueError("Informe aw diretamente, ou x1_nominal/x2_nominal para estima-lo.")
        inv_awt = 2.0 * (x1_nominal + x2_nominal) / (z1 + z2) * math.tan(alpha_n) + _inv(alpha_t)
        alpha_wt = alpha_t
        for _ in range(100):
            f = _inv(alpha_wt) - inv_awt
            fp = math.tan(alpha_wt) ** 2
            step = f / fp
            alpha_wt -= step
            if abs(step) < 1e-14:
                break
        a_ref = (z1 + z2) * mn / (2.0 * math.cos(beta))
        aw = a_ref * math.cos(alpha_t) / math.cos(alpha_wt)

    # --- formulas ISO 21771 ---
    def db_formula(z):
        return abs(z) * mn / math.sqrt(math.tan(alpha_n) ** 2 + math.cos(beta) ** 2)

    db1 = db_formula(z1)
    db2 = db_formula(z2)

    alpha_wt_iso = math.acos(
        abs(z1 + z2) * (mn * math.cos(alpha_t) / (2.0 * aw * math.cos(beta)))
    )

    pet = math.pi * db1 / abs(z1)  # deve ser igual usando db2/|z2|

    g_alpha = 0.5 * (
        math.sqrt(d_inicio_chanfro1 ** 2 - db1 ** 2)
        + (z2 / abs(z2)) * (math.sqrt(d_inicio_chanfro2 ** 2 - db2 ** 2) - 2.0 * aw * math.sin(alpha_wt_iso))
    )

    return g_alpha / pet


def compute_f_ZCa(gear1: GearGeometry, gear2: GearGeometry) -> float:
    """Retorna f_ZCa da Tabela 3 conforme as modificacoes informadas."""
    modificacao_completa = all(
        gear.recuo_cabeca > 0.0 and gear.d_inicio_recuo > 0.0 and gear.crowning > 0.0
        for gear in (gear1, gear2)
    )
    if modificacao_completa:
        return 1.0
    if gear1.recuo_cabeca > 0.0 or gear2.recuo_cabeca > 0.0 or gear1.crowning > 0.0 or gear2.crowning > 0.0:
        return 1.07
    return 1.2


def compute_Z_H(beta_b: float, alpha_wt: float, alpha_t: float) -> float:
    """Calcula o fator de zona ZH (ISO 6336-2, Eq. 16)."""
    return math.sqrt(2.0 * math.cos(beta_b) * math.cos(alpha_wt)
                     / (math.cos(alpha_t) ** 2 * math.sin(alpha_wt)))


def compute_Z_E(E1: float, E2: float, nu1: float, nu2: float) -> float:
    """Calcula o fator de elasticidade ZE (ISO 6336-2, Eq. 24)."""
    return math.sqrt(1.0 / (math.pi * ((1.0 - nu1 ** 2) / E1
                                        + (1.0 - nu2 ** 2) / E2)))


def compute_Z_eps(eps_alpha: float, eps_beta: float) -> float:
    """Calcula o fator de recobrimento para contato (Eq. 29-31)."""
    if eps_alpha < 1.0:
        return 1.0
    if eps_beta == 0.0:
        return math.sqrt((4.0 - eps_alpha) / 3.0)
    if eps_beta < 1.0:
        return math.sqrt((4.0 - eps_alpha) / 3.0 * (1.0 - eps_beta)
                         + eps_beta / eps_alpha)
    return math.sqrt(1.0 / eps_alpha)


def compute_Z_beta(angulo_helice_graus: float) -> float:
    """Calcula o fator de helice Zbeta (ISO 6336-2, Eq. 41)."""
    return math.sqrt(1.0 / math.cos(math.radians(angulo_helice_graus)))


def compute_Rz_H(Rz1: float, Rz2: float, rho_red: float, v_ms: float, viscosidade_40: float) -> float:
    """Calcula a rugosidade relativa de contato Rz_H (ISO 6336-2, Eq. 34).
    
    Parametros
    ----------
    Rz1 : float
        Rugosidade media de um flanco (um)
    Rz2 : float
        Rugosidade media do outro flanco (um)
    rho_red : float
        Raio de curvatura reduzido (mm)
    v_ms : float
        Velocidade tangencial (m/s)
    viscosidade_40 : float
        Viscosidade cinematica a 40°C (cSt)
    
    Retorna
    -------
    float
        Rz_H limitado entre 3.0 e 16.0 conforme ISO 6336-2
    """
    Rz_H = (Rz1 * (10.0 / rho_red) ** 0.33 * (Rz1 / Rz2) ** 0.66) / ((viscosidade_40 * v_ms / 1500.0) ** 0.33)
    
    # Limites estabelecidos pela norma
    if Rz_H > 16.0:
        Rz_H = 16.0
    if Rz_H < 3.0:
        Rz_H = 3.0
    
    return Rz_H


def _compute_M_factors(d_inicio_chanfro1: float, db1: float, z1: int, d_inicio_chanfro2: float, db2: float, 
                        z2: int, eps_alpha: float, alpha_wt: float) -> tuple:
    """Calcula os fatores auxiliares M1 e M2 conforme ISO 6336-2.
    
    Conforme a norma, M1 e M2 dependem de ambas as engrenagens:
    
    M1 = tan(alpha_wt) / sqrt((sqrt((d_inicio_chanfro1/db1)^2 - 1) - (2*pi/z1)) * (sqrt((d_inicio_chanfro2/db2)^2 - 1) - (eps_alpha - 1)*(2*pi/z2)))
    M2 = tan(alpha_wt) / sqrt((sqrt((d_inicio_chanfro2/db2)^2 - 1) - (2*pi/z2)) * (sqrt((d_inicio_chanfro1/db1)^2 - 1) - (eps_alpha - 1)*(2*pi/z1)))
    
    Retorna
    -------
    tuple
        (M1, M2)
    """
    # Termos auxiliares
    term1 = math.sqrt(max((d_inicio_chanfro1 / db1) ** 2 - 1.0, 0.0)) - (2.0 * math.pi / z1)
    term2 = math.sqrt(max((d_inicio_chanfro2 / db2) ** 2 - 1.0, 0.0)) - (eps_alpha - 1.0) * (2.0 * math.pi / z2)
    term3 = math.sqrt(max((d_inicio_chanfro2 / db2) ** 2 - 1.0, 0.0)) - (2.0 * math.pi / z2)
    term4 = math.sqrt(max((d_inicio_chanfro1 / db1) ** 2 - 1.0, 0.0)) - (eps_alpha - 1.0) * (2.0 * math.pi / z1)
    
    # M1 e M2
    denominator_M1 = term1 * term2
    denominator_M2 = term3 * term4
    
    tan_awt = math.tan(alpha_wt)
    
    M1 = tan_awt / math.sqrt(max(denominator_M1, 1e-12)) if denominator_M1 > 0.0 else 1.0
    M2 = tan_awt / math.sqrt(max(denominator_M2, 1e-12)) if denominator_M2 > 0.0 else 1.0
    
    return M1, M2


def compute_contact_factors(Z_H: float, Z_E: float, Z_eps: float,
                            Z_beta: float, Ft: float, d1: float, largura_face: float,
                            u: float, f_ZCa: float, eps_alpha: float,
                            eps_beta: float, gear1: GearGeometry = None,
                            gear2: GearGeometry = None, alpha_wt: float = None) -> dict:
    """Calcula sigma_H0 e os fatores ZB/ZD (ISO 6336-2, Eq. 3 e 17-23).
    
    ZB e ZD sao calculados conforme ISO 6336-2:
    - Se M1 <= 1.0: ZB = 1.0 + eps_beta * (sqrt(f_ZCa) - 1.0)
    - Se M1 > 1.0:  ZB = M1 + eps_beta * (sqrt(f_ZCa) - M1)
    (Aplica-se a mesma logica para ZD em relacao a M2)
    """
    if gear1 is None or gear2 is None or alpha_wt is None:
        raise ValueError("gear1, gear2 e alpha_wt sao necessarios para ZB/ZD.")
    
    # O diametro de base requer o angulo de pressao transversal (alpha_t)
    alpha_t_1 = math.atan(math.tan(math.radians(gear1.angulo_pressao_graus)) / math.cos(math.radians(gear1.angulo_helice_graus)))
    alpha_t_2 = math.atan(math.tan(math.radians(gear2.angulo_pressao_graus)) / math.cos(math.radians(gear2.angulo_helice_graus)))
    db1 = gear1.do * math.cos(alpha_t_1)
    db2 = gear2.do * math.cos(alpha_t_2)
    
    d_inicio_chanfro1 = gear1.d_inicio_chanfro or gear1.d_ext
    d_inicio_chanfro2 = gear2.d_inicio_chanfro or gear2.d_ext
    
    # Calcula M1 e M2 conforme ISO 6336-2 (ambas as engrenagens são necessárias)
    M1, M2 = _compute_M_factors(d_inicio_chanfro1, db1, gear1.z, d_inicio_chanfro2, db2, gear2.z, eps_alpha, alpha_wt)
    
    # Calcula ZB e ZD conforme ISO 6336-2 (Eq. 22-23)
    if eps_alpha > 2.0:
        ZB = ZD = 1.0
    elif eps_beta >= 1.0:
        ZB = ZD = math.sqrt(f_ZCa)
    elif eps_beta > 0.0 and gear1.angulo_helice_graus != 0.0:
        # Engrenagens helicoidais com eps_beta < 1.0
        if M1 <= 1.0:
            ZB = 1.0 + eps_beta * (math.sqrt(f_ZCa) - 1.0)
        else:
            ZB = M1 + eps_beta * (math.sqrt(f_ZCa) - M1)
        
        if M2 <= 1.0:
            ZD = 1.0 + eps_beta * (math.sqrt(f_ZCa) - 1.0)
        else:
            ZD = M2 + eps_beta * (math.sqrt(f_ZCa) - M2)
    else:
        # Engrenagens retas ou eps_beta = 0
        ZB = M1 if M1 > 1.0 else 1.0
        ZD = M2 if M2 > 1.0 else 1.0
        if u > 1.5:
            ZD = 1.0
    
    sigma_H0 = Z_H * Z_E * Z_eps * Z_beta * math.sqrt((Ft / (d1 * largura_face)) * (u + 1.0) / u)
    return {"sigma_H0": sigma_H0, "ZB": ZB, "ZD": ZD}


def compute_Z_W_pair(mat_pinion: str, mat_gear: str, HB_pinion: float, HB_gear: float, 
                     Rz_H: float, u: float, N_L: float) -> tuple[float, float]:
    """Calcula Z_W1 (Pinhao) e Z_W2 (Coroa) com base na Secao 13 da ISO 6336-2.
    
    Parametros
    ----------
    mat_pinion : str
        Tipo de material do pinhao
    mat_gear : str
        Tipo de material da coroa
    HB_pinion : float
        Dureza Brinell do pinhao
    HB_gear : float
        Dureza Brinell da coroa
    Rz_H : float
        Rugosidade relativa de contato
    u : float
        Razao de reducao (z2/z1)
    N_L : float
        Ciclos de vida esperados
    
    Retorna
    -------
    tuple[float, float]
        (Z_W1 para o pinhao, Z_W2 para a coroa)
    """
    # Z_W1 para o pinhao (engrenagem mais dura/motora) e sempre 1.0 na norma
    Z_W1 = 1.0
    Z_W2 = 1.0
    
    is_static = (N_L <= 1e5)
    
    # Condicao: Ambos endurecidos superficialmente -> Z_W = 1.0 para ambos
    if mat_pinion in SURFACE_HARDENED and mat_gear in SURFACE_HARDENED:
        return 1.0, 1.0
        
    # Clausula 13.3.1: Pinhao Endurecido Superficialmente + Coroa Beneficiada/Macica
    if mat_pinion in SURFACE_HARDENED and mat_gear in THROUGH_HARDENED:
        if is_static:
            if HB_gear < 130.0:
                Z_W2 = 1.05
            elif 130.0 <= HB_gear <= 470.0:
                Z_W2 = 1.05 - (HB_gear - 130.0) / 6800.0
            else:
                Z_W2 = 1.0
        else: # Reference / Long life
            base = (3.0 / Rz_H) ** 0.15
            if HB_gear < 130.0:
                Z_W2 = 1.2 * base
            elif 130.0 <= HB_gear <= 470.0:
                Z_W2 = (1.2 - (HB_gear - 130.0) / 1700.0) * base
            else:
                Z_W2 = base

    # Clausula 13.3.2: Pinhao Beneficiado + Coroa Beneficiada
    elif mat_pinion in THROUGH_HARDENED and mat_gear in THROUGH_HARDENED:
        if is_static:
            Z_W2 = 1.0
        else:
            u_eff = min(u, 20.0)
            ratio = HB_pinion / HB_gear
            if ratio < 1.2:
                Z_W2 = 1.0
            elif 1.2 <= ratio <= 1.7:
                A = 0.00898 * ratio - 0.00829
                Z_W2 = 1.0 + A * (u_eff - 1.0)
            else:
                Z_W2 = 1.0 + 0.00698 * (u_eff - 1.0)
                
    # Clausula 13.3.3: Pinhao Endurecido Superficialmente + Coroa Ferro Fundido Nodular
    elif mat_pinion in SURFACE_HARDENED and mat_gear in DUCTILE_IRON:
        if is_static:
            Z_W2 = 1.0
        else:
            if HB_gear < 162.0:
                Z_W2 = 1.2
            elif 162.0 <= HB_gear <= 344.0:
                Z_W2 = 1.2 - (1.87 * HB_gear - 303.6) / 1700.0
            else:
                Z_W2 = 1.0

    # Nota Geral da Clausula 13.3.1.1: O encruamento nunca pode reduzir a resistencia.
    # Se o desgaste severo (Rz_H alto) reduzir Z_W2 para menos de 1.0, fixa-se em 1.0.
    Z_W2 = max(Z_W2, 1.0)
    
    return Z_W1, Z_W2


def compute_Z_L_Z_v_Z_R_Z_W(viscosidade_40: float, v_ms: float, sigma_Hlim: float,
                            Rz1: float, Rz2: float, rho_red: float,
                            mat_pinion: str, mat_gear: str, HB_pinion: float, 
                            HB_gear: float, u: float, N_L: float) -> dict:
    """Calcula os fatores de lubrificacao, velocidade, rugosidade e encruamento.
    
    Calcula:
    - ZL: Fator de lubrificacao (ISO 6336-2, Eq. 35)
    - Zv: Fator de velocidade (ISO 6336-2, Eq. 36)
    - ZR: Fator de rugosidade (ISO 6336-2, Eq. 38)
    - ZW1, ZW2: Fatores de encruamento (ISO 6336-2, Secao 13) - para pinhao e coroa
    """
    if sigma_Hlim < 850.0:
        C_ZL, C_ZR = 0.83, 0.15
    elif sigma_Hlim > 1200.0:
        C_ZL, C_ZR = 0.91, 0.08
    else:
        C_ZL = sigma_Hlim / 437.5 + 0.6357
        C_ZR = 0.32 - 0.0002 * sigma_Hlim
    
    ZL = C_ZL + 4.0 * (1.0 - C_ZL) / (1.2 + 134.0 / viscosidade_40) ** 2
    Zv = C_ZL + 0.02 + 2.0 * (1.0 - C_ZL - 0.02) / math.sqrt(0.8 + 32.0 / max(v_ms, 1e-6))
    
    # Calcula Rz_H para uso em ZR e ZW
    Rz_H = compute_Rz_H(Rz1, Rz2, rho_red, v_ms, viscosidade_40)
    
    # ZR: Fator de rugosidade (ISO 6336-2, Eq. 38)
    rz10 = ((Rz1 + Rz2) / 2.0) * (10.0 / max(rho_red, 1e-9)) ** (1.0 / 3.0)
    ZR = (3.0 / max(rz10, 1e-9)) ** C_ZR
    
    # ZW: Fator de encruamento baseado em Secao 13 - retorna tupla (ZW1, ZW2)
    ZW1, ZW2 = compute_Z_W_pair(mat_pinion, mat_gear, HB_pinion, HB_gear, Rz_H, u, N_L)
    
    return {"ZL": ZL, "Zv": Zv, "ZR": ZR, "ZW1": ZW1, "ZW2": ZW2, "Rz_H": Rz_H}


def face_overlap_ratio(largura_face: float, angulo_helice_graus: float, mn: float) -> float:
    """Grau de recobrimento de sobreposicao (face contact ratio), eps_beta:
    """
    return largura_face * math.sin(math.radians(angulo_helice_graus)) / (math.pi * mn)


def load_distribution_factor(eps_beta: float, eps_alpha_n: float) -> float:
    """Fator de influencia para distribuicao de carga f_epsilon:
    """
    if eps_beta <= 0.0:
        return 1.0 if eps_alpha_n < 2.0 else 0.7
    if eps_beta < 1.0:
        if eps_alpha_n < 2.0:
            return (1.0 - eps_beta + (eps_beta / eps_alpha_n)) ** 0.5
        else:
            return (((1.0 - eps_beta) / 2.0) + (eps_beta / eps_alpha_n)) ** 0.5
    return eps_alpha_n ** -0.5

def _compute_Y_beta(eps_beta: float, angulo_helice_graus: float) -> float:
    """Calcula o Fator Helicoidal (Y_beta)."""
    # Limite padrão da ISO para eps_beta neste cálculo
    eps_b_limitado = min(eps_beta, 1.0)
    
    beta_rad = math.radians(angulo_helice_graus)
    Y_beta = (1.0 - eps_b_limitado * (angulo_helice_graus / 120.0)) * (1.0 / (math.cos(beta_rad) ** 3))
    
    return max(Y_beta, 0.0) 

def _compute_YB(d_raiz: float, d_ext: float, d_furo: float) -> float:
    """Calcula o Fator de Coroa Dentada (YB)."""
    if d_furo <= 0:
        return 1.0 # Eixo maciço, não é coroa dentada
        
    sR = (d_raiz - d_furo) / 2.0
    ht = (d_ext - d_raiz) / 2.0
    
    if ht == 0:
        return 1.0
        
    ratio = sR / ht
    
    if ratio >= 1.2:
        return 1.0
    elif 0.5 < ratio < 1.2:
        return 1.6 * math.log(2.242 * (ht / sR))
    else:
        print(f"  [AVISO] sR/ht = {ratio:.3f}. A norma indica que valores <= 0.5 devem ser evitados.")
        return 1.6 * math.log(2.242 * (ht / sR))

def _compute_YDT(eps_alpha_n: float, classe_ISO: int) -> float:
    """Calcula o Fator de Grande Engrenagem (YDT)."""
    if eps_alpha_n <= 2.05 or (eps_alpha_n > 2.05 and classe_ISO > 4):
        return 1.0
    elif 2.05 < eps_alpha_n <= 2.5 and classe_ISO <= 4:
        return -0.666 * eps_alpha_n + 2.366
    elif eps_alpha_n > 2.5 and classe_ISO <= 4:
        return 0.7
    return 1.0


# ============================================================================
# Funcao principal
# ============================================================================

def mesh_f_epsilon(gear1: "GearGeometry", gear2: "GearGeometry", epsilon_alpha_n: float) -> float:
    """Calcula f_epsilon para o par de engrenagens. Usa a MENOR das duas larguras de face
    (largura_face), pois e ela que limita fisicamente a regiao de contato efetivo comum ao par.
    """
    b_common = min(gear1.largura_face, gear2.largura_face)
    eps_beta = face_overlap_ratio(b_common, gear1.angulo_helice_graus, gear1.mn)
    return load_distribution_factor(eps_beta, epsilon_alpha_n)


def compute_YF(g: GearGeometry, epsilon_alpha: float, f_epsilon: float, eps_beta: float) -> ToothFormResult:
    """Calcula o fator de forma do dente YF (ISO 6336-3, Clausula 6.2, metodo
    B, engrenagens externas), ja incluindo o fator f_epsilon.
    """
    mn = g.mn
    alpha_n = math.radians(g.angulo_pressao_graus)
    hfP = g.hfP  # derivado automaticamente de do, d_raiz, x, mn

    # --- engrenagem virtual ---
    vg = virtual_gear_params(g, epsilon_alpha)
    zn = vg["zn"]
    den = vg["den"]
    dbn = vg["dbn"]

    # ===================================================================
    # NOVA TRAVA PARA MARCHA DE RÉ (eps_alpha < 1.0)
    # Traz o ponto de aplicação B de volta para a ponta chanfrada do dente.
    # ===================================================================
    if epsilon_alpha < 1.0:
            den = vg["dan"]
    # ===================================================================

    alpha_en = _alpha_en(dbn, den)
    gamma_e = _gamma_e(g.x, zn, alpha_n, alpha_en)
    alpha_Fen = _alpha_Fen(alpha_en, gamma_e)

    # --- E, G, H, theta ---
    spr = g.pr - g.q  # 0 se nao houver protuberancia/rebaixo
    E = _compute_E(mn, hfP, alpha_n, spr, g.raio_pe_dente)
    G = g.raio_pe_dente / mn - hfP / mn + g.x
    T = math.pi / 3.0  # externas
    H = (2.0 / zn) * (math.pi / 2.0 - E / mn) - T
    theta = _solve_theta(G, zn, H)

    # --- sFn, rhoF ---
    raio_pe_dente_mn = g.raio_pe_dente / mn
    sFn = _sFn_over_mn(zn, theta, G, raio_pe_dente_mn) * mn
    rho_F = _rhoF_over_mn(raio_pe_dente_mn, G, theta, zn) * mn

    # --- hFe ---
    hFe = _hFe_external(mn, gamma_e, alpha_Fen, den, zn, theta, G, raio_pe_dente_mn)

    # --- YF ---
    YF_raw = (6.0 * (hFe / mn) * math.cos(alpha_Fen)) / (((sFn / mn) ** 2) * math.cos(alpha_n))
    YF_final = YF_raw * f_epsilon

    # --- Demais fatores Y ---
    YS = _compute_YS(sFn, hFe, rho_F)
    Y_beta = _compute_Y_beta(eps_beta, g.angulo_helice_graus)
    YB = _compute_YB(g.d_raiz, g.d_ext, g.d_furo)
    YDT = _compute_YDT(vg["epsilon_alpha_n"], g.classe_ISO)
    

    return ToothFormResult(
        zn=zn,
        beta_b_deg=math.degrees(vg["beta_b"]),
        dn=vg["dn"], dbn=dbn, dan=vg["dan"], den=den,
        epsilon_alpha_n=vg["epsilon_alpha_n"],
        alpha_en_deg=math.degrees(alpha_en),
        gamma_e_deg=math.degrees(gamma_e),
        alpha_Fen_deg=math.degrees(alpha_Fen),
        E=E, G=G, H=H, theta_deg=math.degrees(theta),
        sFn=sFn, rho_F=rho_F, hFe=hFe, YF=YF_raw, YF_final=YF_final,
        YS=YS, Y_beta=Y_beta, YB=YB, YDT=YDT
    )


# ============================================================================
# Execucao (usa os dados definidos no topo do arquivo)
# ============================================================================

def compute_nominal_forces(torque_Nm: float, rpm: float, do: float) -> dict:
    """
    Calcula a forca tangencial, potencia e velocidade periferica do sistema.
    """
    Ft = 2000.0 * torque_Nm / do
    power_kW = torque_Nm * rpm * math.pi / 30000.0
    v_ms = math.pi * do * rpm / 60000.0
    
    return {
        "Ft": Ft,
        "power_kW": power_kW,
        "v_ms": v_ms
    }


def compute_running_in_allowance(mat_type: str, sigma_Hlim: float,
                                 v_ms: float, f_val: float) -> float:
    """Calcula a taxa de desgaste de amaciamento para o Metodo B."""
    group_a = {"St", "St(cast)", "V", "V(cast)", "GGG(perl., bai.)", "GTS(perl.)"}
    group_b = {"GG", "GGG(ferr.)"}
    group_c = {"Eh", "IF", "NT(nitr.)", "NV(nitr.)", "NV(nitrocar.)"}

    if mat_type in group_a:
        limit = float("inf")
        if 5.0 < v_ms <= 10.0:
            limit = 12800.0 / sigma_Hlim
        elif v_ms > 10.0:
            limit = 6400.0 / sigma_Hlim
        return min((160.0 / sigma_Hlim) * f_val, limit)
    if mat_type in group_b:
        limit = float("inf")
        if 5.0 < v_ms <= 10.0:
            limit = 22.0
        elif v_ms > 10.0:
            limit = 11.0
        return min(0.275 * f_val, limit)
    if mat_type in group_c:
        return min(0.075 * f_val, 3.0)
    return 0.0


def compute_mesh_stiffness(g1: GearGeometry, g2: GearGeometry,
                           eps_alpha: float, spec_load: float) -> tuple[float, float]:
    """Calcula c' e c_gamma_alpha conforme ao Metodo B."""
    beta_rad = math.radians(g1.angulo_helice_graus)
    zn1 = g1.z / math.cos(beta_rad) ** 3
    zn2 = g2.z / math.cos(beta_rad) ** 3

    c1, c2, c3 = 0.04723, 0.15551, 0.25791
    c4, c5, c6 = -0.00635, -0.11654, -0.00193
    c7, c8, c9 = -0.24188, 0.00529, 0.00182
    q_prime = (c1 + c2 / zn1 + c3 / zn2 + c4 * g1.x + c5 * g1.x / zn1
               + c6 * g2.x + c7 * g2.x / zn2 + c8 * g1.x ** 2 + c9 * g2.x ** 2)
    c_th_prime = 1.0 / q_prime

    cB1 = (1.0 + 0.5 * (1.2 - g1.hfP / g1.mn)) * (1.0 - 0.02 * (20.0 - g1.angulo_pressao_graus))
    cB2 = (1.0 + 0.5 * (1.2 - g2.hfP / g2.mn)) * (1.0 - 0.02 * (20.0 - g2.angulo_pressao_graus))
    C_B = 0.5 * (cB1 + cB2)
    c_prime = c_th_prime * 0.8 * 1.0 * C_B * math.cos(beta_rad)
    if 0.0 < spec_load < 100.0:
        c_prime *= (spec_load / 100.0) ** 0.25
    return c_prime, c_prime * (0.75 * eps_alpha + 0.25)


def compute_Kv_method_B(gear1: GearGeometry, gear2: GearGeometry,
                        eps_alpha: float, eps_gamma: float, v_ms: float,
                        Ft: float, sys_params: dict) -> float:
    """Calcula o fator dinamico Kv pelo Metodo B da ISO 6336-1."""
    application_factor = sys_params.get("K_A", 1.0)
    mesh_distribution_factor = sys_params.get("K_gamma", 1.0)
    spec_load = Ft * application_factor * mesh_distribution_factor / min(gear1.largura_face, gear2.largura_face)
    if spec_load <= 0.0:
        return 1.0

    c_prime, c_gamma_alpha = compute_mesh_stiffness(gear1, gear2, eps_alpha, spec_load)
    y_alpha = (compute_running_in_allowance(gear1.mat_type, gear1.sigma_Hlim, v_ms, gear1.f_pb)
               + compute_running_in_allowance(gear2.mat_type, gear2.sigma_Hlim, v_ms, gear2.f_pb)) / 2.0
    y_f = (compute_running_in_allowance(gear1.mat_type, gear1.sigma_Hlim, v_ms, gear1.f_fa)
           + compute_running_in_allowance(gear2.mat_type, gear2.sigma_Hlim, v_ms, gear2.f_fa)) / 2.0
    f_pb_eff = max(0.0, max(gear1.f_pb, gear2.f_pb) - y_alpha)
    f_fa_eff = max(0.0, max(gear1.f_fa, gear2.f_fa) - y_f)

    rho = 7.83e-6
    dm1 = (gear1.d_ext + gear1.d_raiz) / 2.0
    ratio = gear2.z / gear1.z
    db1 = gear1.do * math.cos(math.radians(gear1.angulo_pressao_graus)) / math.cos(math.radians(gear1.angulo_helice_graus))
    m_red = (math.pi / 8.0) * (dm1 / db1) ** 2 * dm1 ** 2 / (1.0 / rho + 1.0 / (rho * ratio ** 2))
    n1 = sys_params.get("rpm", 1000.0)
    nE1 = 30000.0 / (math.pi * gear1.z) * math.sqrt(c_gamma_alpha / m_red)
    n_ratio = n1 / nE1

    subcritical_limit = 0.5 + 0.35 * math.sqrt(spec_load / 100.0) if spec_load < 100.0 else 0.85
    cay = (1.0 / 18.0) * (max(gear1.sigma_Hlim, gear2.sigma_Hlim) / 97.0 - 18.45) ** 2 + 1.5
    bp = c_prime * f_pb_eff / spec_load
    bf = c_prime * f_fa_eff / spec_load
    bk = abs(1.0 - c_prime * cay / spec_load)

    cv1, cv5 = 0.32, 0.47
    if eps_gamma <= 2.0:
        cv2, cv3, cv4, cv6 = 0.34, 0.23, 0.90, 0.47
    else:
        cv2 = 0.57 / (eps_gamma - 0.3)
        cv3 = 0.096 / (eps_gamma - 1.56)
        cv4 = (0.57 - 0.05 * eps_gamma) / (eps_gamma - 1.44)
        cv6 = 0.12 / (eps_gamma - 1.74)
    cv7 = (0.75 if eps_gamma <= 1.5 else
           0.125 * math.sin(math.pi * (eps_gamma - 2.0)) + 0.875 if eps_gamma <= 2.5 else 1.0)

    def calculate_at(n_value: float) -> float:
        if n_value <= subcritical_limit:
            return n_value * (cv1 * bp + cv2 * bf + cv3 * bk) + 1.0
        if n_value <= 1.15:
            return cv1 * bp + cv2 * bf + cv4 * bk + 1.0
        if n_value >= 1.5:
            return cv5 * bp + cv6 * bf + cv7
        return 1.0

    if n_ratio <= subcritical_limit or n_ratio <= 1.15 or n_ratio >= 1.5:
        kv = calculate_at(n_ratio)
    else:
        kv_115 = calculate_at(1.15)
        kv_150 = calculate_at(1.5)
        kv = kv_150 + (kv_115 - kv_150) / 0.35 * (1.5 - n_ratio)
    return max(kv, 1.0)


def compute_y_beta(mat_type: str, sigma_Hlim: float, v_ms: float, F_bx: float) -> float:
    """Calcula a taxa de amaciamento longitudinal (ISO 6336-1, 7.5.3.2)."""
    group_a = {"St", "St(cast)", "V", "V(cast)", "GGG(perl., bai.)", "GTS(perl.)"}
    group_b = {"GG", "GGG(ferr.)"}
    group_c = {"Eh", "IF", "NT(nitr.)", "NV(nitr.)", "NV(nitrocar.)"}

    if mat_type in group_a:
        limit = (25600.0 / sigma_Hlim if 5.0 < v_ms <= 10.0
                 else 12800.0 / sigma_Hlim if v_ms > 10.0 else float("inf"))
        return min((320.0 / sigma_Hlim) * F_bx, limit)
    if mat_type in group_b:
        limit = 45.0 if 5.0 < v_ms <= 10.0 else 22.0 if v_ms > 10.0 else float("inf")
        return min(0.55 * F_bx, limit)
    if mat_type in group_c:
        return min(0.15 * F_bx, 6.0)
    return 0.0


def compute_KHbeta_method_C(gear1, gear2, Ft: float, Kv: float,
                            c_gamma_alpha: float, v_ms: float,
                            sys_params: dict) -> tuple[float, float, float]:
    """Calcula o KH_beta usando o Metodo C da ISO 6336-1:2019 (Secao 7.5)."""
    K_A = sys_params.get("K_A", 1.0)
    K_gamma = sys_params.get("K_gamma", 1.0)
    Fm = Ft * K_A * K_gamma * Kv
    b_min = min(gear1.largura_face, gear2.largura_face)
    Fm_b = Fm / b_min

    if Fm_b <= 0:
        return 1.0, 1.0, 1.0

    c_gamma_beta = 0.85 * c_gamma_alpha
    f_ma = math.sqrt(gear1.f_Hb**2 + gear2.f_Hb**2)
    
    # --- VERIFICACAO DE MODIFICACOES DA LINHA DE FLANCO ---
    tem_abaulamento = (
        getattr(gear1, "crowning", 0.0) > 0.0
        or getattr(gear2, "crowning", 0.0) > 0.0
    )
    tem_correcao_helice = (
        getattr(gear1, "correcao_helice", False)
        or getattr(gear2, "correcao_helice", False)
    )

    # Aplicacao exata da Tabela 12 da ISO 6336-1.
    if tem_correcao_helice and tem_abaulamento:
        B1 = 0.10
        B2 = 0.50
    elif tem_correcao_helice:
        B1 = 0.10
        B2 = 1.00
    elif tem_abaulamento:
        B1 = 0.50
        B2 = 0.50
    else:
        B1 = 1.00
        B2 = 1.00

    # Empenamento do eixo (f_sh)
    if gear1.dist_entre_mancais > 0 and gear1.d_furo > 0:
        k_unit = 0.023
        razao_d = gear1.do / gear1.d_furo
        distancia_s_mancal = getattr(
            gear1, "distancia_s_mancal", gear1.deslocamento
        )
        
        f_sh = Fm_b * k_unit * (abs(1 + gear1.K_linha * (gear1.dist_entre_mancais * distancia_s_mancal / (gear1.do**2)) * razao_d**4 - 0.3) + 0.3)* ((b_min / gear1.do) ** 2)
    else:
        f_sh = 1.0 * gear1.f_Hb

    # --- LOGICA MARCA DE CONTATO FAVORAVEL ---
    marca_contato_favoravel = True
    f_Hb5_1 = 0.05 * math.sqrt(gear1.do) + 0.35 * math.sqrt(b_min) + 4.0
    f_Hb5_2 = 0.05 * math.sqrt(gear2.do) + 0.35 * math.sqrt(b_min) + 4.0
    f_Hb5 = round_iso1328(max(f_Hb5_1, f_Hb5_2))
    
    # A norma define F_bx_min rigorosamente pela Equacao 58
    F_bx_min = max(0.005 * Fm_b, 0.5 * max(gear1.f_Hb, gear2.f_Hb))

    if marca_contato_favoravel:
        # Equacao 55 da ISO 6336-1: F_bx = |1.33 * B1 * f_sh - f_Hb5| >= F_bx_min
        F_bx_calc = abs(1.33 * f_sh * B1 - f_Hb5)
        F_bx = max(F_bx_calc, F_bx_min)
    else:
        # Equacao 54 da ISO 6336-1: F_bx = 1.33 * B1 * f_sh + B2 * f_ma >= F_bx_min
        F_bx_calc = 1.33 * f_sh * B1 + f_ma * B2
        F_bx = max(F_bx_calc, F_bx_min)

    # Amaciamento e Desalinhamento Efetivo
    y_beta = (compute_y_beta(gear1.mat_type, gear1.sigma_Hlim, v_ms, F_bx) +
              compute_y_beta(gear2.mat_type, gear2.sigma_Hlim, v_ms, F_bx)) / 2.0
    F_by = max(0.0, F_bx - y_beta)

    # Calculo final do KH_beta
    condicao_contato = (F_by * c_gamma_beta) / (2.0 * Fm_b)
    if condicao_contato >= 1.0:
        KH_beta = max(math.sqrt(2.0 * F_by * c_gamma_beta / Fm_b), 2.0)
    else:
        KH_beta = 1.0 + condicao_contato
    return KH_beta, B1, B2


def compute_KFbeta(KH_beta: float, gear1: GearGeometry, gear2: GearGeometry,
                   b_eff_flexao_1: float, b_eff_flexao_2: float) -> float:
    """Calcula KF_beta para a raiz do dente (ISO 6336-1, secao 7.6)."""
    h1 = (gear1.d_ext - gear1.d_raiz) / 2.0
    h2 = (gear2.d_ext - gear2.d_raiz) / 2.0
    bh_ratio = max(3.0, min(b_eff_flexao_1 / h1, b_eff_flexao_2 / h2))
    N_F = bh_ratio ** 2 / (1.0 + bh_ratio + bh_ratio ** 2)
    return KH_beta ** N_F


def compute_K_alpha_method_B(gear1, gear2, Ft: float, Kv: float, KH_beta: float,
                             c_gamma_alpha: float, eps_alpha: float, eps_gamma: float,
                             v_ms: float, sys_params: dict,
                             b_eff_flexao_1: float, b_eff_flexao_2: float) -> tuple[float, float]:
    """Calcula os Fatores Transversais KH_alpha e KF_alpha - ISO 6336-1 Secao 8.3."""
    K_A = sys_params.get("K_A", 1.0)
    K_gamma = sys_params.get("K_gamma", 1.0)
    b_min = min(gear1.largura_face, gear2.largura_face)
    FtH_b = (Ft * K_A * K_gamma * Kv * KH_beta) / b_min
    FtF_b = max(
        (Ft * K_A * K_gamma * Kv * KH_beta) / b_eff_flexao_1,
        (Ft * K_A * K_gamma * Kv * KH_beta) / b_eff_flexao_2,
    )

    if FtH_b <= 0 or FtF_b <= 0:
        return 1.0, 1.0

    # --- LOGICA KISSSOFT: REGRA DOS 50% PARA MODIFICACAO DE PERFIL ---
    tem_modificacao_perfil = True

    f_pb_1 = gear1.f_pb * 0.5 if tem_modificacao_perfil else gear1.f_pb
    f_pb_2 = gear2.f_pb * 0.5 if tem_modificacao_perfil else gear2.f_pb

    # Amaciamento calculado com o passo reduzido
    y_alpha = (compute_running_in_allowance(gear1.mat_type, gear1.sigma_Hlim, v_ms, f_pb_1) +
               compute_running_in_allowance(gear2.mat_type, gear2.sigma_Hlim, v_ms, f_pb_2)) / 2.0

    f_pb_max = max(f_pb_1, f_pb_2)
    erro_efetivo = max(0.0, f_pb_max - y_alpha)

    # Calculo dos fatores transversal de contato e de flexao separadamente.
    if eps_gamma <= 2.0:
        K_alpha_H = (eps_gamma / 2.0) * (0.9 + 0.4 * c_gamma_alpha * erro_efetivo / FtH_b)
        K_alpha_F = (eps_gamma / 2.0) * (0.9 + 0.4 * c_gamma_alpha * erro_efetivo / FtF_b)
    else:
        coeficiente = 0.4 * math.sqrt(2.0 * (eps_gamma - 1.0) / eps_gamma) * c_gamma_alpha * erro_efetivo
        K_alpha_H = 0.9 + coeficiente / FtH_b
        K_alpha_F = 0.9 + coeficiente / FtF_b

    # Limites (Eq. 75 e 76)
    limite_F = eps_gamma / (0.25 * eps_alpha + 0.75)

    Z_epsilon = 1.0  # Placeholder provisorio
    
    # Limite para contato (Eq. 75)
    limite_H = eps_gamma / (eps_alpha * (Z_epsilon**2))

    KF_alpha = max(1.0, min(K_alpha_F, limite_F))
    KH_alpha = max(1.0, min(K_alpha_H, eps_gamma))

    return KH_alpha, KF_alpha


def compute_Y_NT(mat_type: str, N_L: float) -> float:
    """Calcula o fator de vida util baseado nos ciclos de carga (ISO 6336-3)."""
    N_inf = 3e6
    N_max = 1e10

    if N_L <= N_inf:
        return 1.0
    if N_L >= N_max:
        return 0.85

    log_NL = math.log10(N_L)
    log_Ninf = math.log10(N_inf)
    log_Nmax = math.log10(N_max)
    proporcao = (log_NL - log_Ninf) / (log_Nmax - log_Ninf)
    return 1.0 - proporcao * (1.0 - 0.85)


def compute_Z_NT(mat_type: str, N_L: float) -> float:
    """Calcula o Fator de Vida (Z_NT) baseado na ISO 6336-2 (Figura 6 e Tabela 5).
    
    Seleciona a curva apropriada conforme o tipo de material e interpola
    logaritmicamente para obter o fator de vida útil no contato.
    """
    if N_L < 10**4:
        N_L = 10**4  # O limite estático do gráfico começa em 10^4
    elif N_L > 10**10:
        N_L = 10**10 # O limite de fadiga infinita encerra em 10^10
        
    log_N = math.log10(N_L)
    
    # Curva 2 (Sem pitting): St, V, GGG(perl., bai.), GTS(perl.), Eh, IF
    if mat_type in {"St", "St(cast)", "V", "V(cast)", "GGG(perl., bai.)", "GTS(perl.)", "Eh", "IF"}:
        x_pts = [5.0, math.log10(5e7), 10.0]
        y_pts = [1.6, 1.0, 0.85]
        
    # Curva 3: GG, GGG(ferr.), NT(nitr.), NV(nitr.)
    elif mat_type in {"GG", "GGG(ferr.)", "NT(nitr.)", "NV(nitr.)"}:
        x_pts = [5.0, math.log10(2e6), 10.0]
        y_pts = [1.3, 1.0, 0.85]
        
    # Curva 4: NV(nitrocar.)
    elif mat_type == "NV(nitrocar.)":
        x_pts = [5.0, math.log10(2e6), 10.0]
        y_pts = [1.1, 1.0, 0.85]
        
    else:
        # Fallback de segurança (Curva 2)
        x_pts = [5.0, math.log10(5e7), 10.0]
        y_pts = [1.6, 1.0, 0.85]
        
    # Interpolação Linear no eixo Y e Logarítmica no eixo X
    if log_N <= x_pts[0]:
        return y_pts[0]
    elif log_N >= x_pts[2]:
        return y_pts[2]
    elif log_N <= x_pts[1]:
        return y_pts[0] + (y_pts[1] - y_pts[0]) * (log_N - x_pts[0]) / (x_pts[1] - x_pts[0])
    else:
        return y_pts[1] + (y_pts[2] - y_pts[1]) * (log_N - x_pts[1]) / (x_pts[2] - x_pts[1])


def compute_YR_rel_T(mat_type: str, Rz_raiz: float) -> float:
    """Calcula o fator de superficie YR_rel_T (ISO 6336-3)."""
    group_c = {"Eh", "IF", "NT(nitr.)", "NV(nitr.)", "NV(nitrocar.)"}

    if mat_type in group_c:
        YR_rel_T = 1.674 - 0.529 * (Rz_raiz + 1.0) ** 0.1
    else:
        YR_rel_T = 5.306 - 4.203 * (Rz_raiz + 1.0) ** 0.01

    return max(0.8, min(YR_rel_T, 1.1))


def compute_YX(mat_type: str, mn: float) -> float:
    """Calcula o fator dimensional Y_X (ISO 6336-3)."""
    group_c = {"Eh", "IF", "NT(nitr.)", "NV(nitr.)", "NV(nitrocar.)"}

    if mat_type in group_c:
        if mn <= 5.0:
            return 1.0
        if mn <= 30.0:
            return 1.03 - 0.006 * mn
        return 0.85
    if mn <= 5.0:
        return 1.0
    if mn <= 30.0:
        return 1.05 - 0.01 * mn
    return 0.75


def compute_Y_drelT(mat_type: str, sFn: float, rho_F: float) -> float:
    """Calcula o Fator de Sensibilidade ao Entalhe (Y_drelT) - ISO 6336-3."""
    
    # 1. Parâmetro de entalhe (qs)
    qs = sFn / (2.0 * rho_F)
    
    # 2. Gradiente de tensão relativo da engrenagem real (chi_star) -> Fórmulas 76 e 77
    chi_star = 0.2 * (1.0 + 2.0 * qs)
    
    # 3. Gradiente de tensão relativo da engrenagem de referência (chi_star_T) com qs = 2.5
    chi_star_T = 1.2
    
    # 4. Tabela 4: Valores da espessura da camada de deslizamento (rho')
    group_c = {"Eh", "IF", "NT(nitr.)", "NV(nitr.)", "NV(nitrocar.)"}
    group_a = {"V", "V(cast)"}

    if mat_type in group_c:
        rho_prime = 0.0030   # Item 10 da Tabela 4: Eh, IF (root)
    elif mat_type in group_a:
        rho_prime = 0.0894   # Requer interpolação ou lógica baseada em sigma_S (Item 6, 7, 8, 9)
    else:
        rho_prime = 0.1300   # Placeholder (ajustar conforme Tabela 4 para outros materiais)

    # 5. Fator relativo de sensibilidade ao entalhe (Fórmula 75)
    numerador = 1.0 + math.sqrt(rho_prime * chi_star)
    denominador = 1.0 + math.sqrt(rho_prime * chi_star_T)
    Y_drelT = numerador / denominador

    return Y_drelT


def compute_sigma_FG(gear: GearGeometry) -> tuple[float, float, float]:
    """Calcula Sigma_FG e os fatores de resistencia associados."""
    Y_ST = 2.0
    Y_M = 1.0
    Y_RrelT = compute_YR_rel_T(gear.mat_type, gear.Rz_raiz)
    Y_X = compute_YX(gear.mat_type, gear.mn)
    sigma_FG = (gear.sigma_Flim * Y_ST * gear.Y_drelT * Y_RrelT
                * Y_X * gear.Y_NT * Y_M)
    return sigma_FG, Y_RrelT, Y_X

def inv_inversa(involute_val: float, tol: float = 1e-8, max_iter: int = 100) -> float:
    """Encontra o ângulo (radianos) a partir da evolvente via Newton-Raphson."""
    alpha = (3.0 * involute_val) ** (1.0 / 3.0)
    
    for _ in range(max_iter):
        f = math.tan(alpha) - alpha - involute_val
        df = math.tan(alpha) ** 2
        if df == 0:
            break
        delta = f / df
        alpha -= delta
        if abs(delta) < tol:
            break
            
    return alpha

def calcular_folga_nominal(engrenagem1: dict, engrenagem2: dict, par_dados: dict) -> dict:
    """
    Calcula a folga de operação extraindo os dados diretamente da estrutura de dicionário.
    Assume que 'mn', 'alpha_n' e 'beta' podem ser lidos da engrenagem 1 ou do par.
    """
    z1 = engrenagem1['z']
    z2 = engrenagem2['z']
    x1 = engrenagem1['x']
    x2 = engrenagem2['x']
    
    mn = engrenagem1['mn']
    alfa_n = math.radians(engrenagem1['alpha_n'])
    beta = math.radians(engrenagem1['beta'])
    
    aw = par_dados['aw']
    
    mt = mn / math.cos(beta)
    alfa_t = math.atan(math.tan(alfa_n) / math.cos(beta))
    beta_b = math.asin(math.sin(beta) * math.cos(alfa_n))
    
    ad = (z1 + z2) * mt / 2.0
    cos_alfa_wt = (ad / aw) * math.cos(alfa_t)
    
    if cos_alfa_wt > 1.0:
        raise ValueError(f"Distância entre eixos aw={aw} impossível para a engrenagem calculada.")
        
    alfa_wt = math.acos(cos_alfa_wt)
    
    # Ângulo de pressão de folga zero (alfa_wt_0)
    inv_alfa_t = _inv(alfa_t)
    inv_alfa_wt0 = inv_alfa_t + 2.0 * math.tan(alfa_n) * ((x1 + x2) / (z1 + z2))
    alfa_wt0 = inv_inversa(inv_alfa_wt0)
    
    # Cálculo Final das Folgas (Backlash)
    inv_alfa_wt = _inv(alfa_wt)
    j_tw = 2.0 * aw * (inv_alfa_wt - inv_alfa_wt0)
    j_nw = j_tw * math.cos(alfa_wt) * math.cos(beta_b)
    j_rw = j_tw / (2.0 * math.tan(alfa_wt))

    return {
        "j_tw": round(j_tw, 4),
        "j_nw": round(j_nw, 4),
        "j_rw": round(j_rw, 4)
    }


def executar_calculos(dict_gear1, dict_gear2, dict_system, distancia_entre_centros, verbose=True):
    gear1 = GearGeometry(**dict_gear1)
    gear2 = GearGeometry(**dict_gear2)
    folga_nominal = calcular_folga_nominal(
        {
            "z": gear1.z,
            "x": gear1.x,
            "mn": gear1.mn,
            "alpha_n": gear1.angulo_pressao_graus,
            "beta": gear1.angulo_helice_graus,
        },
        {"z": gear2.z, "x": gear2.x},
        {"aw": distancia_entre_centros},
    )
    dict_system = dict(dict_system)
    padroes_sistema = {
        "viscosidade_40": 220.0,
        "K_A": 1.75,
        "K_gamma": 1.0,
        "FS_min_contato": 1.0,
        "FS_min_flexao": 1.0,
    }
    for parametro, valor_padrao in padroes_sistema.items():
        if dict_system.get(parametro) is None:
            dict_system[parametro] = valor_padrao

    vida_ciclos_pinhao = max(dict_system["vida_ciclos_pinhao"], 3e6)

    esforcos = compute_nominal_forces(dict_system["torque_Nm"], dict_system["rpm"], gear1.do)
    b_min = min(gear1.largura_face, gear2.largura_face)
    b_eff_flexao_1 = min(gear1.largura_face, b_min + 2.0 * gear1.mn)
    b_eff_flexao_2 = min(gear2.largura_face, b_min + 2.0 * gear2.mn)

    eps_alpha = transverse_contact_ratio(
        z1=gear1.z, z2=gear2.z, mn=gear1.mn,
        angulo_pressao_graus=gear1.angulo_pressao_graus, angulo_helice_graus=gear1.angulo_helice_graus,
        d_inicio_chanfro1=gear1.d_inicio_chanfro or gear1.d_ext, d_inicio_chanfro2=gear2.d_inicio_chanfro or gear2.d_ext,
        x1_nominal=gear1.x, x2_nominal=gear2.x,
        aw=distancia_entre_centros,
    )
    if verbose:
        print(f"epsilon_alpha (calculado via ISO 21771) = {eps_alpha:.4f}\n")

    beta_b = math.asin(math.sin(math.radians(gear1.angulo_helice_graus)) * math.cos(math.radians(gear1.angulo_pressao_graus)))
    eps_alpha_n = eps_alpha / math.cos(beta_b) ** 2
    eps_beta = face_overlap_ratio(b_min, gear1.angulo_helice_graus, gear1.mn)
    f_eps = mesh_f_epsilon(gear1, gear2, eps_alpha_n)
    eps_gamma = eps_alpha + eps_beta
    c_prime, c_gamma_alpha = compute_mesh_stiffness(
        gear1, gear2, eps_alpha,
        (esforcos["Ft"] * dict_system["K_A"] * dict_system["K_gamma"]) / b_min,
    )
    kv_method_b = compute_Kv_method_B(
        gear1, gear2, eps_alpha, eps_gamma, esforcos["v_ms"], esforcos["Ft"], dict_system
    )
    KH_beta, B1, B2 = compute_KHbeta_method_C(
        gear1, gear2, esforcos["Ft"], kv_method_b, c_gamma_alpha, esforcos["v_ms"], dict_system
    )
    KF_beta = compute_KFbeta(
        KH_beta, gear1, gear2, b_eff_flexao_1, b_eff_flexao_2
    )
    KH_alpha, KF_alpha = compute_K_alpha_method_B(
        gear1, gear2, esforcos["Ft"], kv_method_b, KH_beta, c_gamma_alpha,
        eps_alpha, eps_gamma, esforcos["v_ms"], dict_system,
        b_eff_flexao_1, b_eff_flexao_2,
    )

    alpha_n = math.radians(gear1.angulo_pressao_graus)
    beta = math.radians(gear1.angulo_helice_graus)
    alpha_t = math.atan(math.tan(alpha_n) / math.cos(beta))
    beta_b = math.asin(math.sin(beta) * math.cos(alpha_n))
    alpha_wt = math.acos(
        (gear1.z + gear2.z) * gear1.mn * math.cos(alpha_t)
        / (2.0 * distancia_entre_centros * math.cos(beta))
    )
    Z_H = compute_Z_H(beta_b, alpha_wt, alpha_t)
    Z_E = compute_Z_E(gear1.E_modulus, gear2.E_modulus,
                      gear1.nu_poisson, gear2.nu_poisson)
    Z_eps = compute_Z_eps(eps_alpha, eps_beta)
    Z_beta = compute_Z_beta(gear1.angulo_helice_graus)
    f_ZCa = compute_f_ZCa(gear1, gear2)
    contact_factors = compute_contact_factors(
        Z_H, Z_E, Z_eps, Z_beta, esforcos["Ft"], gear1.do,
        b_min, gear2.z / gear1.z, f_ZCa,
        eps_alpha, eps_beta, gear1, gear2, alpha_wt,
    )
    rho1 = 0.5 * gear1.do * math.cos(alpha_t) * math.tan(alpha_wt)
    rho2 = 0.5 * gear2.do * math.cos(alpha_t) * math.tan(alpha_wt)
    rho_red = (rho1 * rho2) / (rho1 + rho2)
    surface_factors = compute_Z_L_Z_v_Z_R_Z_W(
        dict_system["viscosidade_40"], esforcos["v_ms"], min(gear1.sigma_Hlim, gear2.sigma_Hlim),
        gear1.Rz_dente, gear2.Rz_dente, rho_red,
        gear1.mat_type, gear2.mat_type, gear1.HB, gear2.HB, gear2.z / gear1.z, 
        vida_ciclos_pinhao
    )
    contact_sigma_factor = math.sqrt(
        dict_system["K_A"] * dict_system["K_gamma"] * kv_method_b * KH_beta * KH_alpha
    )
    sigma_H1 = contact_factors["ZB"] * contact_factors["sigma_H0"] * contact_sigma_factor
    sigma_H2 = contact_factors["ZD"] * contact_factors["sigma_H0"] * contact_sigma_factor

    if verbose:
        print(f"epsilon_beta = {eps_beta:.4f}")
        print(f"f_epsilon = {f_eps:.4f}")
        print("\n=== FATORES DE CARGA (ISO 6336-1) ===")
        print(f"  KA (Aplicacao) = {dict_system['K_A']:.4f}")
        print(f"  K_gamma (Malha) = {dict_system['K_gamma']:.4f}")
        print(f"  Kv (Dinamico) = {kv_method_b:.4f}")
        print(f"  KH_beta (Distr. longitudinal, contato) = {KH_beta:.4f}")
        print(f"  B1 = {B1:.4f} | B2 = {B2:.4f}")
        print(f"  KF_beta = {KF_beta:.4f} (Distr. longitudinal, raiz)")
        print(f"  KH_alpha (Distr. transversal, contato) = {KH_alpha:.4f}")
        print(f"  KF_alpha = {KF_alpha:.4f} (Distr. transversal, raiz)\n")
        Z_X = 1.0
    else:
        Z_X = 1.0

    # Variáveis para armazenar resultados
    res_sigma_F1 = res_sigma_F2 = None
    res_sigma_H1 = res_sigma_H2 = None
    res_SF1 = res_SF2 = None
    res_SH1 = res_SH2 = None

    for nome, gear in [("Engrenagem 1", gear1), ("Engrenagem 2", gear2)]:
        b_eff = b_eff_flexao_1 if nome == "Engrenagem 1" else b_eff_flexao_2

        # O número de ciclos da coroa é menor, reduzido pela relação de transmissão (z1/z2)
        if nome == "Engrenagem 1":
            NL_atual = vida_ciclos_pinhao
        else:
            NL_atual = vida_ciclos_pinhao * (gear1.z / gear2.z)
        
        r = compute_YF(gear, eps_alpha, f_eps, eps_beta)
        gear.Y_NT = compute_Y_NT(gear.mat_type, NL_atual)
        Y_drelT = compute_Y_drelT(gear.mat_type, r.sFn, r.rho_F)
        gear.Y_drelT = Y_drelT
        sigma_F0 = (esforcos["Ft"] / (b_eff * gear.mn) * r.YF_final * r.YS
                * r.Y_beta * r.YB * r.YDT)
        sigma_F = sigma_F0 * dict_system["K_A"] * dict_system["K_gamma"] * kv_method_b * KF_beta * KF_alpha
        sigma_FG, Y_RrelT, Y_X = compute_sigma_FG(gear)
        SF = sigma_FG / sigma_F
        FS_min_flexao = dict_system["FS_min_flexao"]
        sigma_FP = sigma_FG / FS_min_flexao
        ZNT = compute_Z_NT(gear.mat_type, NL_atual)
        # Seleciona ZW1 para Engrenagem 1 (pinhao) ou ZW2 para Engrenagem 2 (coroa)
        ZW_atual = surface_factors["ZW1"] if nome == "Engrenagem 1" else surface_factors["ZW2"]
        sigma_HG_with_ZX = gear.sigma_Hlim * ZNT * surface_factors["ZL"] * surface_factors["Zv"] * surface_factors["ZR"] * ZW_atual * Z_X
        sigma_H = sigma_H1 if nome == "Engrenagem 1" else sigma_H2
        SH = sigma_HG_with_ZX / sigma_H
        
        # Armazenar resultados antes de terminar o loop
        if nome == "Engrenagem 1":
            res_sigma_F1 = sigma_F
            res_sigma_H1 = sigma_H
            res_SF1 = SF
            res_SH1 = SH
        else:
            res_sigma_F2 = sigma_F
            res_sigma_H2 = sigma_H
            res_SF2 = SF
            res_SH2 = SH
        
        if verbose:
            print(f"\n=== {nome} ===")
            print(
                f"  Codigo da engrenagem: "
                f"{gear.codigo_engrenagem or 'Nao informado'}"
            )
            print(f"\n--- PARAMETROS GEOMETRICOS ---")
            print(f"  hfP (derivado) = {gear.hfP:.4f} mm")
            print(f"  den   = {r.den:.3f} mm")
            print(f"  sFn   = {r.sFn:.3f} mm")
            print(f"  rho_F = {r.rho_F:.3f} mm")
            print(f"  hFe   = {r.hFe:.3f} mm")
            print(f"  alpha_Fen = {r.alpha_Fen_deg:.3f} deg")
            
            print(f"\n--- FLEXAO (Raiz do Dente) ---")
            print(f"  N_L (ciclos de carga) = {NL_atual:.2e}")
            print(f"  b_eff (largura efetiva) = {b_eff:.3f} mm")
            print(f"  Fatores Y: YF_final = {r.YF_final:.3f} | YS = {r.YS:.3f} | Y_beta = {r.Y_beta:.3f} | YB = {r.YB:.3f} | YDT = {r.YDT:.3f}")
            print(f"  Fatores Resistencia: Y_NT = {gear.Y_NT:.3f} | Y_drelT = {Y_drelT:.3f} | YR_rel_T = {Y_RrelT:.3f} | Y_X = {Y_X:.3f}")
            print(f"  Sigma_F0 (nominal) = {sigma_F0:.3f} MPa")
            print(f"  Sigma_F (efetiva com todos os K) = {sigma_F:.3f} MPa")
            print(f"  Sigma_FG (limite admissivel) = {sigma_FG:.3f} MPa")
            print(f"  Sigma_FP (admissivel com FS_min_flexao={FS_min_flexao:.3f}) = {sigma_FP:.3f} MPa")
            print(f"  SF (fator de seguranca) = {SF:.3f} {'[APROVADO]' if SF >= FS_min_flexao else '[REPROVADO]'}")
            
            print(f"\n--- CONTATO (Flancos do Dente - Pitting) ---")
            print(f"  ZH = {Z_H:.4f} | ZE = {Z_E:.4f} | Z_eps = {Z_eps:.4f} | Z_beta = {Z_beta:.4f} | Z_X = {Z_X:.4f}")
            print(f"  sigma_H0 (tensao nominal de contato) = {contact_factors['sigma_H0']:.3f} MPa")
            print(f"  ZB = {contact_factors['ZB']:.4f} | ZD = {contact_factors['ZD']:.4f} | f_ZCa = {f_ZCa:.4f}")
            print(f"  Fatores Resistencia: ZNT = {ZNT:.4f} | ZL = {surface_factors['ZL']:.4f} | Zv = {surface_factors['Zv']:.4f} | ZR = {surface_factors['ZR']:.4f} | ZW = {ZW_atual:.4f} | Z_X = {Z_X:.4f}")
            print(f"  sigma_H{1 if nome == 'Engrenagem 1' else 2} (tensao nominal) = {sigma_H:.3f} MPa")
            print(f"  sigma_HG (limite admissivel) = {sigma_HG_with_ZX:.3f} MPa")
            print(f"  SH (fator de seguranca) = {SH:.3f} {'[APROVADO]' if SH >= 1.0 else '[REPROVADO]'}")
            
            # Status final: APROVADO somente se passar em FLEXAO E CONTATO
            status_flexao = "APROVADO" if SF >= FS_min_flexao else "REPROVADO"
            status_contato = "APROVADO" if SH >= 1.0 else "REPROVADO"
            status_final = "APROVADO" if (SF >= FS_min_flexao and SH >= 1.0) else "REPROVADO"
            print(f"\n--- CRITERIO DE FALHA ---")
            print(f"  Flexao:  {status_flexao}")
            print(f"  Contato: {status_contato}")
            print(f"  RESULTADO FINAL: {status_final}")
    
    if verbose:
        mn = gear1.mn

        print("\n--- FOLGA NOMINAL DE OPERACAO ---")
        print(f"  Folga tangencial (j_tw) = {folga_nominal['j_tw']:.4f} mm")
        print(f"  Folga normal (j_nw) = {folga_nominal['j_nw']:.4f} mm")
        print(f"  Folga radial (j_rw) = {folga_nominal['j_rw']:.4f} mm")
        
        # --- Cálculos ISO 6336-5 ---
        if mn <= 10.0:
            eht_hopt = 0.15 * mn
        else:
            eht_hopt = 0.083 * mn + 0.67
            
        eht_fopt_min = 0.1 * mn
        eht_fopt_max = 0.2 * mn
        eht_max_iso = min(0.4 * mn, 6.0)
        
        # --- Cálculos ANSI/AGMA 2001 ---
        san1 = compute_san(gear1)
        san2 = compute_san(gear2)

        agma_normal = 3.046349 * ((25.4 / mn) ** -0.86105)
        agma_heavy = 6.723202 * ((25.4 / mn) ** -1.12481)

        agma_max1 = min(0.4 * mn, 0.56 * san1)
        agma_max2 = min(0.4 * mn, 0.56 * san2)
        
        # --- Impressão dos Resultados ---
        print("\n" + "="*75)
        print("ESPECIFICAÇÕES DE CEMENTAÇÃO RECOMENDADAS")
        print("="*75)
        print(f"Módulo Normal (mn): {mn:.2f} mm")
        
        print("--- NORMA ISO 6336-5 ---")
        print(f"Ideal contra Pitting (Eht_Hopt): {eht_hopt:.2f} mm")
        print(f"Ideal contra Flexão (Eht_Fopt):  {eht_fopt_min:.2f} a {eht_fopt_max:.2f} mm")
        print(f"MÁXIMA permitida (Eht_max):      {eht_max_iso:.2f} mm (Para o par)")
        print("Nota: Profundidade efetiva medida até o limite de 550 HV para ISO.\n")
        
        print("--- NORMA ANSI/AGMA 2001 ---")
        print(f"Camada Mínima Normal (Normal case):     {agma_normal:.2f} mm")
        print(f"Camada Mínima Pesada (Heavy case):      {agma_heavy:.2f} mm")
        print(f"MÁXIMA Engr. 1 (min[0.4m, 0.56s]): {agma_max1:.2f} mm")
        print(f"MÁXIMA Engr. 2 (min[0.4m, 0.56s]): {agma_max2:.2f} mm")
        print("Nota: Profundidade efetiva (he_min) medida até o limite de 515 HV (50 HRC) para AGMA.")
        print("="*75 + "\n")

    # Retornar dicionário com os resultados
    return {
        "sigma_F1": res_sigma_F1, "sigma_F2": res_sigma_F2,
        "sigma_H1": res_sigma_H1, "sigma_H2": res_sigma_H2,
        "SF1": res_SF1, "SF2": res_SF2,
        "SH1": res_SH1, "SH2": res_SH2
    }
