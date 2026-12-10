# Throughput Studio

[English](README.md) · [Português (Brasil)](README.pt-BR.md)

Interface gráfica para o [iperf3](https://software.es.net/iperf/), criada para facilitar testes de vazão de rede sem precisar digitar os mesmos comandos a cada medição. A proposta é auxiliar no diagnóstico cotidiano de redes, desde a verificação de uma conexão cabeada até a comparação manual de resultados de diferentes testes de Wi-Fi.

[Downloads e versões](https://github.com/MakerHR/throughput-studio/releases) · [Reportar um problema](https://github.com/MakerHR/throughput-studio/issues)

![Configuração do cliente do Throughput Studio no Windows](docs/screenshots/client.png)

## Recursos

- Testes de cliente TCP e UDP, incluindo os modos reverso e bidirecional.
- Seis perfis predefinidos, com ajuste de duração, conexões paralelas, intervalo inicial ignorado, banda alvo, janela/buffer de socket e tamanho do buffer de leitura e escrita.
- Gráfico de vazão em tempo real, valores atual, médio e máximo, além de retransmissões TCP ou perda e jitter UDP quando disponíveis na saída.
- Controle do servidor iperf3 pela interface, com porta, endereço de escuta e opção de encerrar após um teste.
- Histórico local de até 500 testes, reutilização dos parâmetros e exportação CSV.
- Prévia do comando gerado e saída original do iperf3 para diagnóstico.

O aplicativo utiliza a biblioteca padrão do Python e o Tkinter. Não exige pacotes Python de terceiros para funcionar, mas **o iperf3 é um requisito externo**.

## Primeiros passos

O projeto está em estágio inicial de desenvolvimento. As capturas de tela mostram a interface no Windows com iperf3 3.22. Linux e macOS são plataformas previstas, mas não foram homologadas para esta publicação. A interface está atualmente em português brasileiro.

### Windows

1. Abra [Releases](https://github.com/MakerHR/throughput-studio/releases) e baixe o executável para Windows, se disponível. Caso contrário, baixe o ZIP do código-fonte e extraia os arquivos.
2. Obtenha uma compilação do iperf3 para Windows pelos links do [guia oficial de downloads do iperf3](https://software.es.net/iperf/obtaining.html). Mantenha as DLLs fornecidas com a compilação junto do `iperf3.exe`. Essas compilações são mantidas pela comunidade, sem suporte oficial da ESnet para Windows.
3. Abra o executável ou execute o script conforme as instruções abaixo. Caso o iperf3 não esteja no `PATH`, clique em **Localizar iperf3…** e selecione o `iperf3.exe`.

O executável empacotado, quando disponibilizado, dispensa a instalação do Python, mas não inclui o iperf3.

### Executando pelo código-fonte

O código atual requer Python 3.8 ou superior com Tkinter; para novas instalações, recomenda-se Python 3.12 ou superior. Utilize uma versão recente do iperf3 (3.7 ou superior para o modo bidirecional; versões antigas não foram validadas aqui).

Instale os pré-requisitos do seu sistema:

**Windows:** instale o [Python](https://www.python.org/downloads/windows/) com suporte a Tcl/Tk e obtenha o iperf3 conforme descrito acima.

**Debian / Ubuntu:**

```bash
sudo apt install python3 python3-tk iperf3
```

**macOS (Homebrew):** instale versões correspondentes do Python e Tk, por exemplo:

```bash
brew install python@3.12 python-tk@3.12 iperf3
```

Baixe o código em [Releases](https://github.com/MakerHR/throughput-studio/releases) ou pela opção **Code → Download ZIP** do repositório. Se utilizar Git, também é possível clonar:

```bash
git clone https://github.com/MakerHR/throughput-studio.git
cd throughput-studio
```

Abra um terminal na pasta extraída ou clonada e execute:

```bash
# Windows
py throughput_studio.py

# Linux / macOS
python3 throughput_studio.py
```

No macOS, utilize `python3.12` caso tenha instalado esse interpretador. Não é necessário executar `pip install` para o uso normal do aplicativo.

## Realizando um teste de rede

1. No computador de destino, abra a aba **Servidor** e clique em **Iniciar servidor**. Utilize um endereço IP acessível a partir do cliente.
2. No outro computador, abra a aba **Cliente**, informe o IP do servidor e selecione um **Perfil**.
3. Clique em **Iniciar** ou pressione `Ctrl+Enter`. O gráfico e a saída do iperf3 são atualizados durante a execução.
4. Consulte o resultado em **Histórico**. Um duplo clique reutiliza os parâmetros de um teste anterior; **Exportar CSV** exporta o histórico.

O outro computador pode utilizar o iperf3 diretamente, sem instalar o Throughput Studio. Para uma verificação local, inicie o servidor e use o botão **localhost** no cliente. Um teste de loopback mede a pilha de rede local do sistema, não a velocidade de uma conexão física.

<details>
<summary>Capturas das abas Servidor e Histórico</summary>

![Controles do servidor no Windows; endereços ocultados](docs/screenshots/server.png)

![Histórico com dois testes de loopback](docs/screenshots/history.png)

</details>

### Perfis disponíveis

| Perfil | Protocolo | Duração | Configuração |
| --- | --- | --- | --- |
| Rápido | TCP | 5 s | 1 conexão |
| Throughput TCP | TCP | 10 s | 4 conexões, omite 2 s |
| Download | TCP | 10 s | 4 conexões, omite 2 s, reverso |
| Bidirecional | TCP | 10 s | 2 conexões, omite 2 s, TX/RX |
| UDP 100 Mbit/s | UDP | 10 s | 1 conexão, banda alvo de 100 Mbit/s |
| Estabilidade | TCP | 60 s | 1 conexão, omite 2 s |

Os perfis ajustam os principais parâmetros do teste. Confira os campos opcionais de janela, buffer e argumentos extras antes de executar outro teste, pois eles não são redefinidos ao selecionar um perfil. No modo UDP, defina uma banda alvo adequada ao enlace (sem especificação, o padrão do iperf3 é 1 Mbit/s).

| Atalho | Ação |
| --- | --- |
| `Ctrl+Enter` | Iniciar teste do cliente |
| `Esc` | Interromper teste do cliente |
| Duplo clique em um registro | Reutilizar seus parâmetros |

## Funcionamento

A interface inicia o iperf3 como subprocesso, recebe a saída textual em uma thread de segundo plano e encaminha as linhas ao loop de eventos do Tkinter para interpretação e atualização do gráfico. O aplicativo utiliza a saída textual convencional, e não o formato JSON em streaming. Atualmente, todo o código está concentrado em um arquivo Python.

A configuração e os últimos 500 registros ficam em `~/.throughput_studio/`, nos arquivos `config.json` e `history.json`. No Windows, a pasta fica no perfil do usuário. Esses arquivos podem conter endereços de servidores testados e o caminho local do iperf3. Feche o aplicativo antes de apagar a pasta para redefinir as configurações e o histórico. Arquivos antigos de `~/.iperf3_studio/` são copiados se os novos ainda não existirem.

O código atual não possui telemetria própria nem histórico em nuvem. A aba Servidor tenta identificar endereços IPv4 por uma consulta de rota UDP usando `8.8.8.8` e uma consulta ao nome do computador. Os testes geram tráfego de rede em direção ao servidor selecionado.

## Solução de problemas

| Problema | O que verificar |
| --- | --- |
| iperf3 não encontrado | Use **Localizar iperf3…** ou adicione o iperf3 ao `PATH`. |
| Tkinter não encontrado | Instale o suporte a Tcl/Tk para seu interpretador Python. |
| Conexão recusada ou timeout | Confira IP, servidor, porta e firewall. A porta padrão é 5201/TCP; testes UDP também exigem liberação do tráfego UDP correspondente. Restrinja o acesso a redes confiáveis. |
| Servidor ocupado | Aguarde o teste atual terminar ou utilize outra instância em uma porta diferente. |
| Vazão UDP próxima de 1 Mbit/s | Ajuste a banda alvo. |
| Opção bidirecional rejeitada | Atualize o iperf3; `--bidir` foi introduzido na versão 3.7. |

## Estado do desenvolvimento

Esta é uma versão inicial, não uma ferramenta de medição de rede certificada. Evite alterar os parâmetros durante um teste. O parser depende do formato textual do iperf3; confira a saída original se houver resultados incompletos ou inconsistentes. O histórico salva resumos, não as séries temporais completas, e ainda não oferece comparação lado a lado.

Entre as melhorias previstas estão a leitura de saída estruturada, o tratamento de testes interrompidos ou com falha, a comparação de resultados, gráficos de histórico, relatórios HTML, localização automática do iperf3 próximo ao aplicativo e builds automatizados para Windows.

Sugestões, relatos de falhas e contribuições são bem-vindos via [Issues](https://github.com/MakerHR/throughput-studio/issues) e [Pull Requests](https://github.com/MakerHR/throughput-studio/pulls). Ao reportar um erro de medição, informe o sistema operacional, a versão do iperf3, o comando gerado e a saída relevante, ocultando endereços ou caminhos privados.

## Licença

MIT — consulte o arquivo [LICENSE](LICENSE).

Throughput Studio é um projeto independente de [MakerHR](https://github.com/MakerHR), sem vínculo com a ESnet, o Lawrence Berkeley National Laboratory ou o projeto iperf3. O iperf3 é desenvolvido pela ESnet e colaboradores e distribuído sob [sua própria licença](https://github.com/esnet/iperf/blob/master/LICENSE).
