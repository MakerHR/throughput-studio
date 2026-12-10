# Throughput Studio

[English](README.md) · [Português (Brasil)](README.pt-BR.md)

A desktop interface for [iperf3](https://software.es.net/iperf/) that makes it easier to run repeatable network throughput tests without typing the same commands every time. It was built for practical network troubleshooting, from checking a wired connection to comparing Wi-Fi performance across separate test runs.

[Downloads and releases](https://github.com/MakerHR/throughput-studio/releases) · [Report an issue](https://github.com/MakerHR/throughput-studio/issues)

![Throughput Studio client configuration on Windows](docs/screenshots/client.png)

## Features

- TCP and UDP client tests, including reverse and bidirectional modes.
- Six built-in test presets, with adjustable duration, parallel streams, omitted intervals, target bitrate, socket buffer/window and read/write buffer length.
- Live throughput chart, current/average/peak readings and TCP retransmissions or UDP loss and jitter when available in the output.
- Integrated iperf3 server controls, with a configurable port, bind address and single-test mode.
- Local history of up to 500 tests, reusable parameters and CSV export.
- Generated command preview and raw iperf3 output for troubleshooting.

The app uses Python's standard library and Tkinter. It does not need third-party Python packages at runtime, but **iperf3 is required separately**.

## Getting started

The application is at an early stage of development. The screenshots show the Windows interface with iperf3 3.22. Linux and macOS are intended to work, but have not been verified for this publication. The interface is currently in Brazilian Portuguese; this English guide does not imply that the application itself has been translated.

### Windows

1. Open [Releases](https://github.com/MakerHR/throughput-studio/releases) and download the Windows executable if one is available. Otherwise, download the source ZIP and extract it.
2. Obtain a Windows build of iperf3 using the links in the [official iperf3 download guide](https://software.es.net/iperf/obtaining.html). Keep any DLLs supplied with the build alongside `iperf3.exe`. Windows builds are community-maintained, not officially supported by ESnet.
3. Open the executable, or run the Python script using the instructions below. Click **Localizar iperf3…** and select `iperf3.exe` if it is not already on your `PATH`.

The packaged executable, if provided, does not need a separate Python installation. It does not bundle iperf3.

### Running from source

Python 3.8 or later with Tkinter is required by the current source; Python 3.12 or later is recommended for new installations. Use a recent iperf3 release (3.7 or later for bidirectional mode; older releases have not been validated here).

Install the prerequisites for your system:

**Windows:** install [Python](https://www.python.org/downloads/windows/) with Tcl/Tk support and obtain iperf3 as described above.

**Debian / Ubuntu:**

```bash
sudo apt install python3 python3-tk iperf3
```

**macOS (Homebrew):** install matching Python and Tk packages, for example:

```bash
brew install python@3.12 python-tk@3.12 iperf3
```

Download the source from [Releases](https://github.com/MakerHR/throughput-studio/releases) or use **Code → Download ZIP** on the repository page. If you use Git, you can also clone it:

```bash
git clone https://github.com/MakerHR/throughput-studio.git
cd throughput-studio
```

Open a terminal in the extracted or cloned directory and run:

```bash
# Windows
py throughput_studio.py

# Linux / macOS
python3 throughput_studio.py
```

On macOS, use `python3.12` if that is the interpreter you installed above. No `pip install` is required for normal operation.

## Running a network test

1. On the destination computer, open **Servidor** (Server) and click **Iniciar servidor** (Start server). Use an IP address reachable from the client.
2. On the other computer, open **Cliente** (Client), enter the server IP and select a preset under **Perfil**.
3. Click **Iniciar** or press `Ctrl+Enter`. The chart and raw output update while the test runs.
4. Review the result in **Histórico** (History). Double-click an entry to reuse its parameters, or select **Exportar CSV** to export the history.

The other computer can run plain iperf3 instead of Throughput Studio. For a quick local check, start the server and use the **localhost** button on the client. A loopback test measures the local software stack, not the speed of a physical network connection.

<details>
<summary>Server and history screenshots</summary>

![Server controls on Windows; local addresses redacted](docs/screenshots/server.png)

![History showing two loopback tests](docs/screenshots/history.png)

</details>

### Built-in presets

| Preset | Protocol | Duration | Settings |
| --- | --- | --- | --- |
| Quick | TCP | 5 s | 1 stream |
| TCP throughput | TCP | 10 s | 4 streams, omit 2 s |
| Download | TCP | 10 s | 4 streams, omit 2 s, reverse |
| Bidirectional | TCP | 10 s | 2 streams, omit 2 s, TX/RX |
| UDP 100 Mbit/s | UDP | 10 s | 1 stream, 100 Mbit/s target |
| Stability | TCP | 60 s | 1 stream, omit 2 s |

Presets set the main test parameters. Check the optional window, buffer and extra-arguments fields before running another test; they are not reset by preset selection. In UDP mode, set a target bitrate appropriate for the link (iperf3 defaults to 1 Mbit/s when none is specified).

| Shortcut | Action |
| --- | --- |
| `Ctrl+Enter` | Start client test |
| `Esc` | Stop client test |
| Double-click a history entry | Reuse its parameters |

## How it works

The interface starts iperf3 as a subprocess, collects its text output through a background thread and passes lines to the Tkinter event loop for parsing and chart updates. It relies on the regular text output rather than the JSON streaming format. The application is currently contained in one Python file.

Configuration and the last 500 history entries are stored in `~/.throughput_studio/` as `config.json` and `history.json`. On Windows this is under your user profile. These files may include test hosts and the local path to iperf3. Close the app before deleting this directory to reset its settings and history. The app copies old configuration/history files from `~/.iperf3_studio/` if the new files do not exist.

There is no application telemetry or cloud history in the current source. The server tab attempts a UDP route lookup using `8.8.8.8` and a local hostname lookup to discover IPv4 addresses. Network tests themselves generate traffic toward the chosen server.

## Troubleshooting

| Problem | What to check |
| --- | --- |
| iperf3 not found | Use **Localizar iperf3…** or put iperf3 on `PATH`. |
| Tkinter not found | Install Tcl/Tk support for your Python interpreter. |
| Connection refused or timeout | Check the destination IP, server status, port and firewall. The default port is 5201/TCP; UDP tests also need the corresponding UDP traffic permitted. Restrict access to trusted networks. |
| Server busy | Wait for the current test to finish or use another server instance on a different port. |
| UDP throughput near 1 Mbit/s | Set a suitable target bitrate. |
| Bidirectional option rejected | Update iperf3; `--bidir` was introduced in 3.7. |

## Development status

This is an early build, not a certified network measurement tool. Keep test parameters unchanged while a test is running. The parser depends on iperf3's text format, and the raw output should be checked if a result appears incomplete or inconsistent. The history currently saves summaries, not full time-series data; it does not provide side-by-side comparisons yet.

Planned improvements include structured output parsing, better handling of interrupted or failed tests, test comparison, history charts, HTML reports, automatic discovery of a nearby iperf3 executable and automated Windows builds.

Bug reports and contributions are welcome through [Issues](https://github.com/MakerHR/throughput-studio/issues) and [Pull Requests](https://github.com/MakerHR/throughput-studio/pulls). For a measurement bug, include the OS, iperf3 version, generated command and relevant output, with private addresses or paths removed.

## License

MIT — see [LICENSE](LICENSE).

Throughput Studio is an independent project by [MakerHR](https://github.com/MakerHR). It is not affiliated with ESnet, Lawrence Berkeley National Laboratory or the iperf3 project. iperf3 is developed by ESnet and contributors and is distributed under [its own license](https://github.com/esnet/iperf/blob/master/LICENSE).
