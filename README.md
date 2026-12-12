# DriverForge

> Design & conceito — **Mateus.G.P** · Licença MIT

Atualizador de drivers para Windows — completo e autónomo. Analisa o hardware,
deteta dispositivos com problemas e atualiza drivers a partir de uma **fonte
pública e verificada**: o **Windows Update / Microsoft Update Catalog** da
Microsoft (todos os drivers WHQL-certificados e assinados). Inspirado no Driver
Booster / Driver Easy, com design moderno.

## O que faz

- **Análise completa** — inventário de todos os drivers + dispositivos com erro.
- **Pontuação de saúde** do sistema (medidor animado).
- **Atualizações verificadas** — procura drivers novos no Windows Update e
  instala-os com 1 clique.
- **Backup de drivers** — exporta todos os drivers de terceiros.
- **Ponto de restauro** — cria um ponto de restauro antes de atualizar.
- **Otimização automática** — num clique: restauro + backup + instalar tudo.
- **Auto-atualização (OTA)** — procura novas versões no GitHub e atualiza-se.
- **Informação do sistema** — OS, CPU, GPU, RAM, modelo, BIOS.

## Instalar (recomendado)

Transfira o instalador da página de
[Releases](https://github.com/mateus1pereira3/DriverForge/releases) —
**`DriverForge-Setup.exe`** — e execute-o. Instala por utilizador (sem UAC),
cria atalhos no Menu Iniciar e no Ambiente de trabalho e regista-se em
"Adicionar ou remover programas". A partir daí abre pelo atalho; use
**DriverForge (Administrador)** para instalar drivers, backup e restauro.

A app atualiza-se sozinha: em **Definições → Atualizações da aplicação (OTA)**.

## Correr a partir do código (dev)

Duplo-clique num dos ficheiros:

- **`DriverForge.bat`** — modo normal (análise, drivers, sistema, procura de
  atualizações). Não precisa de administrador.
- **`DriverForge (Admin).bat`** — pede elevação (UAC). Necessário para
  **instalar** drivers, fazer **backup** e criar **ponto de restauro**.

A app abre numa janela própria (Microsoft Edge em modo aplicação). Ao fechar a
janela, o servidor local encerra automaticamente.

### Requisitos

- Windows 10/11
- Python 3 no PATH (já presente nesta máquina)
- Microsoft Edge (vem com o Windows) — opcional; sem ele abre no navegador
  predefinido.

> Não é preciso instalar bibliotecas: o backend usa apenas a biblioteca padrão
> do Python e o PowerShell do Windows.

## Como funciona (resumo técnico)

```
Janela (Edge --app)  ──HTTP/JSON──  Backend Python (stdlib)  ──►  PowerShell
   frontend/                           backend/server.py            backend/ps/*.ps1
                                       backend/engine/              WMI · PnP · WUA · pnputil
```

- O frontend fala com um pequeno servidor HTTP local em `127.0.0.1`.
- Operações demoradas (análise, procura, instalação) correm como *jobs*
  assíncronos; o frontend faz *polling* do estado.
- O motor PowerShell faz o trabalho real no Windows. Os drivers vêm sempre do
  Windows Update (fonte oficial), nunca de sites de terceiros.

## Estrutura

```
driverforge/
  backend/
    server.py            Servidor HTTP + API + gestor de jobs
    engine/              Camada Python (scan, updates, backup, sistema)
    ps/                  Scripts PowerShell do motor
  frontend/              UI (HTML/CSS/JS)
  launch.ps1             Launcher (servidor + janela + elevação)
  DriverForge.bat        Abrir (normal)
  DriverForge (Admin).bat  Abrir (administrador)
  build_exe.ps1          (Opcional) empacotar o backend como .exe
  PROJECT.md             Arquitetura
```

## Segurança

- **Análise e informação**: não requerem administrador.
- **Instalar / backup / restauro**: requerem administrador (a app eleva via UAC).
- Antes de instalar, a app recomenda e permite criar um ponto de restauro.
- Fonte de drivers 100% Microsoft (verificada). Nada de terceiros.

## Construir o instalador

Requer `pip install pyinstaller`.

```powershell
powershell -ExecutionPolicy Bypass -File installer/build.ps1
```

Gera dois ficheiros em `dist/`:

- **`DriverForge.exe`** — a aplicação (servidor + janela, com os scripts e o
  frontend embebidos).
- **`DriverForge-Setup.exe`** — o instalador que distribui nas Releases.

## Autoria

Design, conceito e desenvolvimento — **Mateus.G.P**. Licença MIT (ver `LICENSE`).
