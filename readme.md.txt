# Simulador de Engrenagens — ISO 6336

Aplicação web desenvolvida em Python e Streamlit para cálculo estrutural de pares de engrenagens cilíndricas (retas e helicoidais) conforme a norma ISO 6336 (Método C), análise de folga nominal (backlash) e dimensionamento geométrico/camada de cementação para engrenagens isoladas.

---

## Estrutura de Arquivos

| Arquivo | Função |
| :--- | :--- |
| `app.py` | Interface gráfica (Streamlit). Gerencia menus, upload de planilhas, formulários de entrada e exibição dos resultados. |
| `calculos.py` | Motor matemático. Contém as equações da ISO 6336, cálculo de folgas e sugestão de camada cementada. |
| `biblioteca_de_materiais.py` | Banco de dados com propriedades mecânicas e limites de fadiga de alguns aços. |
| `requirements.txt` | Lista de bibliotecas Python necessárias para o servidor do Streamlit (ou ambiente local) rodar o projeto. |
| `banco_de_engrenagens_modelo.xlsx` | Planilha modelo contendo a estrutura exata de abas e colunas esperada pelo aplicativo no modo de upload. |
| `curva_de_torque.py` | Calcula as tensões de flexão e contato em todos os pontos de uma dada curva de torque. |
| `selecionar_caso.py` | Seleciona um dos casos da planilha para rodar os cálculos localmente. |
| `entradas.py` | Permite a entrada de dados manual para rodar localmente. |


---

## Como Rodar Localmente (Offline)

Caso o aplicativo na nuvem esteja indisponível ou a equipe deseje testar alterações antes de publicar:

1. Certifique-se de ter o Python instalado na máquina.
2. Abra o terminal (Prompt de Comando, PowerShell ou terminal do VS Code) na pasta do projeto.
3. Instale as dependências (necessário apenas na primeira vez):
   ```bash
   pip install -r requirements.txt
4. Rode o arquivo `selecionar_caso.py`, para rodar o código com os dados da planilha `banco_de_engrenagens_modelo.xlsx`, ou rode `entradas.py` para entrar manualmente com os dados

App desenvolvido por: Estêvão Lusardo