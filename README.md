# 🕵️‍♂️ Inspetor Seb (Modelo de Visão)

## 📖 Descrição do Projeto
O **Inspetor Seb** é um sistema de visão computacional desenvolvido para o monitoramento e inspeção automatizada de cargas. Utilizando inteligência artificial através do modelo de detecção de objetos **YOLOv8**, o sistema é capaz de analisar imagens ou vídeos, identificar elementos dentro de regiões de interesse específicas (mapeadas dinamicamente via JSON) e gerar relatórios automatizados de controle.

Ideal para automação de processos logísticos, conferência em esteiras/pátios e segurança operacional, o Inspetor Seb registra as auditorias finalizadas diretamente em um arquivo de exportação.

## 🚀 Tecnologias Utilizadas
* **[Python](https://www.python.org/):** Linguagem de programação base do projeto.
* **[YOLOv8 (Ultralytics)](https://docs.ultralytics.com/):** Modelo de Deep Learning State-of-the-Art (SOTA) utilizado para a detecção de objetos em tempo real (utilizando os pesos leves `yolov8n.pt`).
* **[OpenCV](https://opencv.org/):** Biblioteca de visão computacional para captura, manipulação de imagens e processamento dos frames.
* **JSON & CSV:** Arquitetura de dados para parametrização das áreas de detecção (`regioes.json`) e log de saídas/relatórios (`relatorio_cargas.csv`).

## ⚙️ Ferramentas e CI/CD
Para garantir a qualidade do código e a entrega contínua, o projeto pode ser integrado com:
* **[GitHub Actions](https://github.com/features/actions):** Pipeline de CI/CD configurado para automação de testes, linting (verificação de formatação de código com `flake8` ou `black`) e verificação de dependências a cada *push* ou *pull request* na branch principal.
* **Gestão de Dependências:** Uso de ambiente virtual estruturado para manter as versões das bibliotecas travadas (prevenindo quebras de código em outras máquinas).

---

## 🛠️ Como Executar o Projeto

Siga os passos abaixo para configurar e rodar o Inspetor Seb no seu ambiente de desenvolvimento local:

### 1. Pré-requisitos
Certifique-se de ter o **Python 3.8+** instalado na sua máquina. É altamente recomendável utilizar um ambiente virtual para evitar conflitos de bibliotecas globais.

### 2. Clonando o repositório
```bash
git clone [https://github.com/MurilloMalheiros/inspetorSeb.git](https://github.com/MurilloMalheiros/inspetorSeb.git)
cd inspetorSeb
