# DriverForge — Atualizador de Drivers para Windows

Aplicação de desktop para Windows que faz tudo sozinha: analisa o hardware,
deteta drivers em falta/desatualizados, obtém drivers **de uma fonte pública e
verificada** e instala-os com segurança (ponto de restauro + backup).

Inspirada em Driver Booster / Driver Easy, mas com design moderno e fonte
100% legítima.

## Fonte de drivers: pública e verificada

A app usa **exclusivamente** a base de dados oficial da Microsoft:

- **Windows Update Agent (WUA)** — API COM `Microsoft.Update.Session`.
- **Microsoft Update Catalog** — catálogo público da Microsoft.

Todos os drivers aqui são **WHQL-certificados e assinados digitalmente** pela
Microsoft. A app nunca descarrega de sites de terceiros. Cada atualização mostra
fabricante, data, versão e estado de assinatura antes de instalar.

## Arquitetura

```
┌───────────────────────────────┐        ┌──────────────────────────────┐
│  Janela da App (Edge --app)    │  HTTP  │  Backend Python (stdlib)     │
│  Frontend HTML/CSS/JS moderno  │ <────> │  API JSON + gestor de jobs   │
└───────────────────────────────┘  JSON  └───────────────┬──────────────┘
                                                          │ subprocess
                                                          ▼
                                         ┌──────────────────────────────┐
                                         │  Scripts PowerShell (motor)  │
                                         │  WMI / PnP / WUA / pnputil    │
                                         └───────────────┬──────────────┘
                                                          ▼
                                     Windows + Microsoft Update (fonte verificada)
```

### Componentes

- **backend/server.py** — servidor HTTP stdlib, roteia a API JSON, serve o
  frontend, gere jobs assíncronos (scan/search/install são demorados).
- **backend/engine/** — camada Python que invoca PowerShell e faz parse de JSON:
  - `scan.py` — drivers instalados (`Win32_PnPSignedDriver`) e dispositivos com
    problemas (`Get-PnpDevice`).
  - `updates.py` — procura/descarrega/instala drivers via WUA (fonte verificada).
  - `backup.py` — backup (`Export-WindowsDriver`/`pnputil`) e ponto de restauro
    (`Checkpoint-Computer`).
  - `system.py` — info do sistema, verificação de admin, elevação.
  - `psbridge.py` — execução segura de PowerShell e parse de JSON.
- **backend/ps/** — scripts PowerShell do motor (um por operação).
- **frontend/** — UI (dashboard, scan, lista de drivers, backup, definições).
- **launch.ps1 / run.bat** — arrancam o backend e abrem a janela Edge; elevam a
  admin quando é preciso instalar/fazer backup.

## Funcionalidades

1. **Scan completo** — inventário de todos os drivers + dispositivos com erro.
2. **Deteção de desatualizados** — via Windows Update (fonte verificada).
3. **Atualização com 1 clique** — descarrega e instala os selecionados.
4. **Segurança** — ponto de restauro automático + backup dos drivers antes de
   instalar; rollback possível.
5. **Backup / Restauro de drivers** — exporta e reinstala pacotes de driver.
6. **Info do sistema** — OS, CPU, GPU, RAM, modelo.
7. **UI moderna** — tema escuro, cartões, animação de scan, barras de progresso.

## Segurança e permissões

- Scan e info: não requerem admin.
- Instalar drivers, backup, ponto de restauro: requerem admin → a app eleva via
  UAC (`Start-Process -Verb RunAs`).
- Operações destrutivas pedem confirmação explícita na UI.
