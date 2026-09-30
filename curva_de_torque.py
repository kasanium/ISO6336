"""
ANÁLISE DE TENSÕES ATRAVÉS DA CURVA DE TORQUE DO MOTOR
"""

import numpy as np
import matplotlib.pyplot as plt
from calculos import executar_calculos
from biblioteca_de_materiais import get_material_properties

def analisar_curva(gear1, gear2, system, dist_centros, rpm_arr, torque_arr):
    """
    Executa a análise para uma curva de torque, imprime os resultados e gera os gráficos.
    Retorna a figura do matplotlib e os status de aprovação.
    """
    rpms, torques = [], []
    sigma_H1_list, sigma_H2_list = [], []
    sigma_F1_list, sigma_F2_list = [], []
    SF1_list, SF2_list = [], []
    SH1_list, SH2_list = [], []
    
    print("=" * 80)
    print("ANÁLISE DE CURVA DE TORQUE - ENGRENAGEM ISO 6336")
    print("=" * 80)
    
    z_g1 = gear1.get('z', 0)
    z_g2 = gear2.get('z', 0)
    mat_g1 = gear1.get('material', '20MnCr5')
    mat_g2 = gear2.get('material', '20MnCr5')
    iso_g1 = gear1.get('classe_ISO', 9)
    propriedades_g1 = get_material_properties(mat_g1)
    propriedades_g2 = get_material_properties(mat_g2)
    
    print(f"\nGEAR1 (Pinhão): {z_g1} dentes | GEAR2 (Coroa): {z_g2} dentes")
    print(f"Material: {mat_g1} | Classe ISO: {iso_g1}\n")
    print("Iterando sobre pontos da curva de motor...\n")
    
    for i, (rpm_atual, torque_atual) in enumerate(zip(rpm_arr, torque_arr), 1):
        system["rpm"] = float(rpm_atual)
        system["torque_Nm"] = float(torque_atual)
        
        resultados = executar_calculos(gear1, gear2, system, dist_centros, verbose=False)
        
        rpms.append(float(rpm_atual))
        torques.append(float(torque_atual))
        sigma_H1_list.append(resultados["sigma_H1"])
        sigma_H2_list.append(resultados["sigma_H2"])
        sigma_F1_list.append(resultados["sigma_F1"])
        sigma_F2_list.append(resultados["sigma_F2"])
        SF1_list.append(resultados["SF1"])
        SF2_list.append(resultados["SF2"])
        SH1_list.append(resultados["SH1"])
        SH2_list.append(resultados["SH2"])
        
        print(f"  Ponto {i}: RPM = {rpm_atual:6.1f} | Torque = {torque_atual:6.1f} Nm | "
              f"σ_H1 = {resultados['sigma_H1']:7.1f} MPa | σ_F1 = {resultados['sigma_F1']:7.1f} MPa")
    
    print("\n" + "=" * 80)
    print("RESUMO DOS RESULTADOS")
    print("=" * 80)
    print("\nTensão de Contato (MPa):")
    print(f"  Engrenagem 1 (Pinhão): Min = {min(sigma_H1_list):.1f} | Max = {max(sigma_H1_list):.1f}")
    print(f"  Engrenagem 2 (Coroa):  Min = {min(sigma_H2_list):.1f} | Max = {max(sigma_H2_list):.1f}")
    
    print("\nTensão de Flexão (MPa):")
    print(f"  Engrenagem 1 (Pinhão): Min = {min(sigma_F1_list):.1f} | Max = {max(sigma_F1_list):.1f}")
    print(f"  Engrenagem 2 (Coroa):  Min = {min(sigma_F2_list):.1f} | Max = {max(sigma_F2_list):.1f}")
    
    print("\nFator de Segurança - Contato (SH):")
    print(f"  Engrenagem 1 (Pinhão): Min = {min(SH1_list):.3f} | Max = {max(SH1_list):.3f}")
    print(f"  Engrenagem 2 (Coroa):  Min = {min(SH2_list):.3f} | Max = {max(SH2_list):.3f}")
    
    print("\nFator de Segurança - Flexão (SF):")
    print(f"  Engrenagem 1 (Pinhão): Min = {min(SF1_list):.3f} | Max = {max(SF1_list):.3f}")
    print(f"  Engrenagem 2 (Coroa):  Min = {min(SF2_list):.3f} | Max = {max(SF2_list):.3f}")
    
    print("\n" + "=" * 80)
    print("CRITÉRIO DE APROVAÇÃO")
    print("=" * 80)
    
    FS_min_flexao = system.get("FS_min_flexao", 1.0)
    FS_min_contato = system.get("FS_min_contato", 1.0)
    
    contato_ok_g1 = all(sh >= FS_min_contato for sh in SH1_list)
    contato_ok_g2 = all(sh >= FS_min_contato for sh in SH2_list)
    contato_status = "✓ APROVADO" if (contato_ok_g1 and contato_ok_g2) else "✗ REPROVADO"
    
    flexao_ok_g1 = all(sf >= FS_min_flexao for sf in SF1_list)
    flexao_ok_g2 = all(sf >= FS_min_flexao for sf in SF2_list)
    flexao_status = "✓ APROVADO" if (flexao_ok_g1 and flexao_ok_g2) else "✗ REPROVADO"
    
    aprovado_geral = contato_ok_g1 and contato_ok_g2 and flexao_ok_g1 and flexao_ok_g2
    geral_status = "✓ APROVADO" if aprovado_geral else "✗ REPROVADO"
    
    print(f"\nContato (SH ≥ {FS_min_contato:.1f}): {contato_status}")
    if not contato_ok_g1:
        idx_min = SH1_list.index(min(SH1_list))
        print(f"  → Pinhão falha em RPM = {rpms[idx_min]} (SH = {min(SH1_list):.3f})")
    if not contato_ok_g2:
        idx_min = SH2_list.index(min(SH2_list))
        print(f"  → Coroa falha em RPM = {rpms[idx_min]} (SH = {min(SH2_list):.3f})")
        
    print(f"\nFlexão (SF ≥ {FS_min_flexao:.2f}): {flexao_status}")
    if not flexao_ok_g1:
        idx_min = SF1_list.index(min(SF1_list))
        print(f"  → Pinhão falha em RPM = {rpms[idx_min]} (SF = {min(SF1_list):.3f})")
    if not flexao_ok_g2:
        idx_min = SF2_list.index(min(SF2_list))
        print(f"  → Coroa falha em RPM = {rpms[idx_min]} (SF = {min(SF2_list):.3f})")
        
    print(f"\nRESULTADO FINAL: {geral_status}")
    print("=" * 80)
    
    # =========================================================================
    # GRÁFICOS
    # =========================================================================
    fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(12, 8))
    
    # Gráfico 1
    ax1_twin = ax1.twinx()
    ax1.plot(rpms, sigma_H1_list, 'o-', linewidth=2, markersize=8, label='σ_H1 (Pinhão)', color='#1f77b4')
    ax1.plot(rpms, sigma_H2_list, 's-', linewidth=2, markersize=8, label='σ_H2 (Coroa)', color='#ff7f0e')
    ax1.axhline(
        propriedades_g1['sigma_Hlim'], color='#1f77b4', linestyle=':', linewidth=2,
        label=f'σ_Hlim Pinhão ({mat_g1}): {propriedades_g1["sigma_Hlim"]:.0f} MPa',
    )
    ax1.axhline(
        propriedades_g2['sigma_Hlim'], color='#ff7f0e', linestyle=':', linewidth=2,
        label=f'σ_Hlim Coroa ({mat_g2}): {propriedades_g2["sigma_Hlim"]:.0f} MPa',
    )
    ax1_twin.plot(rpms, torques, '--', linewidth=2, label='Torque', color='gray', alpha=0.6)
    
    ax1.set_xlabel('Rotação do Pinhão (RPM)', fontsize=11, fontweight='bold')
    ax1.set_ylabel('Tensão de Contato σ_H (MPa)', fontsize=11, fontweight='bold', color='#1f77b4')
    ax1_twin.set_ylabel('Torque (Nm)', fontsize=11, fontweight='bold', color='gray')
    ax1.set_title('Tensão de Contato (Pitting) - Curva de Torque do Motor', fontsize=12, fontweight='bold', pad=15)
    ax1.grid(True, alpha=0.3, linestyle='--')
    ax1.tick_params(axis='y', labelcolor='#1f77b4')
    ax1_twin.tick_params(axis='y', labelcolor='gray')
    
    lines1, labels1 = ax1.get_legend_handles_labels()
    lines2, labels2 = ax1_twin.get_legend_handles_labels()
    ax1.legend(lines1 + lines2, labels1 + labels2, loc='upper left', fontsize=10)
    ax1.margins(x=0.02)
    
    # Gráfico 2
    ax2_twin = ax2.twinx()
    ax2.plot(rpms, sigma_F1_list, 'o-', linewidth=2, markersize=8, label='σ_F1 (Pinhão)', color='#2ca02c')
    ax2.plot(rpms, sigma_F2_list, 's-', linewidth=2, markersize=8, label='σ_F2 (Coroa)', color='#d62728')
    ax2.axhline(
        propriedades_g1['sigma_Flim'], color='#2ca02c', linestyle=':', linewidth=2,
        label=f'σ_Flim Pinhão ({mat_g1}): {propriedades_g1["sigma_Flim"]:.0f} MPa',
    )
    ax2.axhline(
        propriedades_g2['sigma_Flim'], color='#d62728', linestyle=':', linewidth=2,
        label=f'σ_Flim Coroa ({mat_g2}): {propriedades_g2["sigma_Flim"]:.0f} MPa',
    )
    ax2_twin.plot(rpms, torques, '--', linewidth=2, label='Torque', color='gray', alpha=0.6)
    
    ax2.set_xlabel('Rotação do Pinhão (RPM)', fontsize=11, fontweight='bold')
    ax2.set_ylabel('Tensão de Flexão σ_F (MPa)', fontsize=11, fontweight='bold', color='#2ca02c')
    ax2_twin.set_ylabel('Torque (Nm)', fontsize=11, fontweight='bold', color='gray')
    ax2.set_title('Tensão de Flexão (Raiz do Dente) - Curva de Torque do Motor', fontsize=12, fontweight='bold', pad=15)
    ax2.grid(True, alpha=0.3, linestyle='--')
    ax2.tick_params(axis='y', labelcolor='#2ca02c')
    ax2_twin.tick_params(axis='y', labelcolor='gray')
    
    lines1, labels1 = ax2.get_legend_handles_labels()
    lines2, labels2 = ax2_twin.get_legend_handles_labels()
    ax2.legend(lines1 + lines2, labels1 + labels2, loc='upper left', fontsize=10)
    ax2.margins(x=0.02)
    
    plt.tight_layout()
    
    # Retorna os dados que o Streamlit precisa para montar a interface
    return fig, aprovado_geral, geral_status

def main():
    """Para rodar direto pelo terminal"""
    from entradas import GEAR1, GEAR2, SYSTEM, DISTANCIA_ENTRE_CENTROS
    rpm = np.linspace(800, 2600, 10)
    torque = np.array([480, 550, 580, 580, 580, 570, 530, 500, 425, 300])
    fig, aprov, status = analisar_curva(GEAR1, GEAR2, SYSTEM, DISTANCIA_ENTRE_CENTROS, rpm, torque)
    plt.show()

if __name__ == "__main__":
    main()