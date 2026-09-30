"""
BIBLIOTECA DE MATERIAIS PARA ENGRENAGENS (ISO 6336-5)
Fornece propriedades de fadiga baseadas na norma ISO 6336-5.
"""

# Banco de dados de materiais
# Estrutura: "Nome do Material": {"mat_type": "Sigla", "sigma_Hlim": MPa,
# "sigma_Flim": MPa, "E": MPa, "nu": -}
GEAR_MATERIALS_DB = {
    # Aços Cementados (Case-hardened - Eh)
    "20MnCr5": {
        "mat_type": "Eh",
        "sigma_Hlim": 1500.0,
        "sigma_Flim": 425.0,
        "E": 206000.0,
        "nu": 0.30
    },
    "25MoCr4": {
        "mat_type": "Eh",
        "sigma_Hlim": 1500.0,
        "sigma_Flim": 425.0,
        "E": 206000.0,
        "nu": 0.30
    },
    "18CrNiMo7-6": {
        "mat_type": "Eh",
        "sigma_Hlim": 1500.0,
        "sigma_Flim": 500.0,
        "E": 206000.0,
        "nu": 0.30
    },
    
    # Aços Beneficiados (Through-hardened - V)
    "42CrMo4": {
        "mat_type": "V",
        "sigma_Hlim": 900.0,
        "sigma_Flim": 300.0,
        "E": 206000.0,
        "nu": 0.30
    },
    
    # Ferros Fundidos Nodulares (GGG)
    "EN-GJS-600-3": {
        "mat_type": "GGG(perl., bai.)",
        "sigma_Hlim": 680.0,
        "sigma_Flim": 240.0,
        "E": 170000.0,
        "nu": 0.27
    }
}

def get_material_properties(material_name: str) -> dict:
    """
    Busca as propriedades de fadiga e o tipo de tratamento do material no banco de dados.
    """
    if material_name not in GEAR_MATERIALS_DB:
        raise ValueError(f"Material '{material_name}' nao encontrado na base de dados d_ext ISO 6336-5.")
    
    return GEAR_MATERIALS_DB[material_name]