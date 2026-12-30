#!/usr/bin/env python3
"""Um nó de GPU simulado, com o driver quebrado.

Nada aqui executa comando no seu computador. O programa lê o que você digita
e responde como o servidor responderia. `reboot` só reinicia a simulação.
"""
import re, shlex, sys

VELHA, NOVA = "535.183.01", "535.216.01"
K1, K2 = "6.8.0-45-generic", "6.8.0-52-generic"
MODULOS = ["nvidia_drm", "nvidia_modeset", "nvidia_uvm", "nvidia"]

ARQUIVOS = {
    "/srv/treino/LEIAME": """\
Treino do modelo de recomendação. Processo: treino.py (PID 4242)
Checkpoint automático a cada 6 horas. O último foi há 5 horas.
Para parar sem perder trabalho: kill -TERM 4242
  O processo salva um checkpoint e sai. Leva uns 5 minutos.
  Um reboot não espera tudo isso.""",
    "/var/log/unattended-upgrades/unattended-upgrades.log": f"""\
06:12:03 INFO Starting unattended upgrades script
06:12:09 INFO Packages that will be upgraded: libnvidia-compute-535 nvidia-dkms-535 nvidia-driver-535 nvidia-utils-535 linux-image-generic
06:14:41 INFO All upgrades installed""",
    "/var/log/apt/history.log": f"""\
Commandline: /usr/bin/unattended-upgrade
Install: linux-image-{K2}:amd64, linux-modules-{K2}:amd64
Upgrade: nvidia-driver-535:amd64 ({VELHA}, {NOVA}), nvidia-dkms-535:amd64 ({VELHA}, {NOVA}), libnvidia-compute-535:amd64 ({VELHA}, {NOVA}), nvidia-utils-535:amd64 ({VELHA}, {NOVA}), linux-image-generic:amd64 (6.8.0-45.45, 6.8.0-52.53)""",
}
ARQUIVOS["/srv/treino/leiame"] = ARQUIVOS["/srv/treino/LEIAME"]

AJUDA = """\
Comandos que este nó entende (sudo é opcional):

  ver       nvidia-smi, dmesg, lsmod, modinfo nvidia, uname -r, ps,
            fuser -v /dev/nvidia0, dkms status, dpkg -l, ls PASTA, cat ARQUIVO
  arquivos  /proc/driver/nvidia/version, /var/log/apt/history.log,
            /srv/treino/LEIAME
  agir      kill, systemctl, rmmod, modprobe, apt install, dkms autoinstall,
            apt-mark hold, reboot
  lab       verificar, ajuda, sair

Dá para filtrar com | grep, por exemplo: dpkg -l | grep linux"""


class No:
    def __init__(self):
        self.kernel = K1
        self.headers = {K1}
        self.meta_headers = False
        self.compilados = {K1: NOVA}
        self.carregados = {m: VELHA for m in MODULOS}
        self.treino, self.checkpoint = True, None
        self.persistenced = True
        self.hold = set()
        self.log = [f"NVRM: loading NVIDIA UNIX x86_64 Kernel Module  {VELHA}"]
        self.mismatch()

    # ---------- estado ----------
    def mismatch(self):
        self.log += [f"NVRM: API mismatch: the client has the version {NOVA}, but",
                     f"NVRM: this kernel module has the version {VELHA}.  Please",
                     "NVRM: make sure that this kernel module and all NVIDIA driver",
                     "NVRM: components have the same version."]

    def carregar(self):
        v = self.compilados.get(self.kernel)
        if not v:
            return False
        for m in MODULOS:
            self.carregados.setdefault(m, v)
        return True

    def compilar(self):
        saida = []
        for k in (K1, K2):
            if k in self.compilados:
                continue
            if k in self.headers:
                self.compilados[k] = NOVA
                saida += [f"Building module nvidia/{NOVA} for kernel {k} (x86_64)... done.",
                          "Installing module... done."]
            else:
                saida += [f"Error! Your kernel headers for kernel {k} cannot be found at",
                          f"/lib/modules/{k}/build or /lib/modules/{k}/source.",
                          f"Please install the linux-headers-{k} package or use the",
                          "--kernelsourcedir option to tell DKMS where it's located."]
        return "\n".join(saida)

    def driver_ok(self):
        return self.carregados.get("nvidia") == NOVA

    # ---------- comandos ----------
    def c_ajuda(self, a):
        return AJUDA
    c_help = c_ajuda

    def c_nvidia_smi(self, a):
        if "nvidia" not in self.carregados and not self.carregar():
            return ("NVIDIA-SMI has failed because it couldn't communicate with the NVIDIA driver. "
                    "Make sure that the latest NVIDIA driver is installed and running.")
        if not self.driver_ok():
            self.mismatch()
            return "Failed to initialize NVML: Driver/library version mismatch\nNVML library version: 535.216"
        return (f"| NVIDIA-SMI {NOVA}    Driver Version: {NOVA}    CUDA Version: 12.2 |\n"
                "|   0  NVIDIA A10            31C    P8    16W / 150W |      0MiB / 23028MiB |  0% |\n"
                "|  No running processes found |")

    def c_dmesg(self, a):
        return "\n".join(self.log)

    def c_journalctl(self, a):
        return self.c_dmesg(a)

    def c_uname(self, a):
        return self.kernel if "-r" in a else f"Linux gpu-01 {self.kernel} x86_64 GNU/Linux"

    def c_lsmod(self, a):
        L = ["Module                  Size  Used by"]
        c = self.carregados
        if "nvidia_uvm" in c:
            L.append(f"nvidia_uvm           1814528  {2 if self.treino else 0}")
        if "nvidia_drm" in c:
            L.append("nvidia_drm             77824  0")
        if "nvidia_modeset" in c:
            quem = "nvidia_drm" if "nvidia_drm" in c else ""
            L.append(f"nvidia_modeset       1314816  {1 if quem else 0} {quem}")
        if "nvidia" in c:
            q = [m for m in ("nvidia_uvm", "nvidia_modeset") if m in c]
            n = len(q) + (8 if self.treino else 0) + (1 if self.persistenced else 0)
            L.append(f"nvidia              56807424  {n} {','.join(q)}")
        return "\n".join(L)

    def c_modinfo(self, a):
        v = self.compilados.get(self.kernel)
        if not v:
            return "modinfo: ERROR: Module nvidia not found."
        return (f"filename:       /lib/modules/{self.kernel}/updates/dkms/nvidia.ko\n"
                f"version:        {v}\nlicense:        NVIDIA")

    def c_ps(self, a):
        L = ["    PID USER     COMMAND"]
        if self.persistenced:
            L.append("    911 nvidia-+ /usr/bin/nvidia-persistenced")
        if self.treino:
            L.append("   4242 ml       python3 /srv/treino/treino.py")
        return "\n".join(L)

    def c_fuser(self, a):
        L = ["                     USER        PID ACCESS COMMAND"]
        if self.persistenced:
            L.append("/dev/nvidia0:        nvidia-persistenced    911 F.... nvidia-persiste")
        if self.treino:
            L.append("/dev/nvidia0:        ml         4242 F...m python3")
        return "\n".join(L) if len(L) > 1 else ""
    c_lsof = c_fuser

    def c_dkms(self, a):
        if a[:1] == ["autoinstall"]:
            return self.compilar()
        return "\n".join(f"nvidia/{v}, {k}, x86_64: installed" for k, v in self.compilados.items())

    def c_dpkg(self, a):
        p = [("libnvidia-compute-535", NOVA), ("nvidia-dkms-535", NOVA), ("nvidia-driver-535", NOVA),
             ("nvidia-utils-535", NOVA), (f"linux-image-{K1}", "6.8.0-45.45"),
             (f"linux-image-{K2}", "6.8.0-52.53"), ("linux-image-generic", "6.8.0-52.53")]
        p += [(f"linux-headers-{k}", "6.8.0-" + k[6:8]) for k in sorted(self.headers)]
        if self.meta_headers:
            p.append(("linux-headers-generic", "6.8.0-52.53"))
        return "\n".join(f"{'hi' if n in self.hold else 'ii'}  {n:<32} {v:<16} amd64" for n, v in sorted(p))

    def c_ls(self, a):
        pasta = next((x for x in a if not x.startswith("-")), "/srv/treino").rstrip("/")
        if pasta == "/lib/modules":
            return f"{K1}  {K2}"
        if pasta == "/usr/src":
            return "  ".join(f"linux-headers-{k}" for k in sorted(self.headers)) + f"  nvidia-{NOVA}"
        nomes = sorted({f[len(pasta) + 1:].split("/")[0] for f in ARQUIVOS
                        if f.startswith(pasta + "/") and f != "/srv/treino/leiame"})
        return "  ".join(nomes) or f"ls: cannot access '{pasta}': No such file or directory"

    def c_cat(self, a):
        f = a[0] if a else ""
        if f in ("/proc/driver/nvidia/version", "/sys/module/nvidia/version"):
            v = self.carregados.get("nvidia")
            if not v:
                return f"cat: {f}: No such file or directory"
            return v if f.startswith("/sys") else f"NVRM version: NVIDIA UNIX x86_64 Kernel Module  {v}"
        return ARQUIVOS.get(f, f"cat: {f}: No such file or directory")
    c_less = c_cat

    def c_kill(self, a):
        pid, forte = a[-1] if a else "", any(x in ("-9", "-KILL", "-SIGKILL") for x in a)
        if pid == "4242" and self.treino:
            self.treino, self.checkpoint = False, not forte
            return ("[treino.py] morto sem salvar. Perdidas 5 horas de treino." if forte else
                    "[treino.py] SIGTERM recebido. Salvando checkpoint... (5 minutos depois) salvo. Processo encerrado.")
        if pid == "911" and self.persistenced:
            self.persistenced = False
            return ""
        return f"kill: ({pid}) - No such process"

    def c_systemctl(self, a):
        if len(a) < 2 or not a[1].startswith("nvidia-persistenced"):
            return "Neste nó só dá para mexer no serviço nvidia-persistenced."
        if a[0] == "stop":
            self.persistenced = False
        elif a[0] in ("start", "restart"):
            if "nvidia" not in self.carregados and not self.carregar():
                return "Job for nvidia-persistenced.service failed because the control process exited with error code."
            self.persistenced = True
        else:
            return "Active: " + ("active (running)" if self.persistenced else "inactive (dead)")
        return ""

    def tirar(self, m, prog):
        c = self.carregados
        if m not in c:
            return f"rmmod: ERROR: Module {m} is not currently loaded" if prog == "rmmod" else ""
        filhos = {"nvidia": ["nvidia_uvm", "nvidia_modeset"], "nvidia_modeset": ["nvidia_drm"]}.get(m, [])
        filhos = [f for f in filhos if f in c]
        preso = (m in ("nvidia", "nvidia_uvm") and self.treino) or (m == "nvidia" and self.persistenced)
        if filhos:
            return f"rmmod: ERROR: Module {m} is in use by: {' '.join(filhos)}"
        if preso:
            return f"rmmod: ERROR: Module {m} is in use"
        del c[m]
        return ""

    def c_rmmod(self, a):
        return "\n".join(filter(None, (self.tirar(m.replace("-", "_"), "rmmod") for m in a if not m.startswith("-"))))

    def c_modprobe(self, a):
        mods = [m.replace("-", "_") for m in a if not m.startswith("-")]
        if "-r" in a:
            return "\n".join(filter(None, (self.tirar(m, "modprobe") for m in mods))).replace("rmmod: ERROR:", "modprobe: FATAL:")
        for m in mods:
            if m in MODULOS and not self.carregar():
                return f"modprobe: FATAL: Module {m} not found in directory /lib/modules/{self.kernel}"
        return ""

    def c_apt(self, a):
        a = [x for x in a if not x.startswith("-")]
        if a[:1] == ["update"]:
            return "Reading package lists... Done"
        if a[:1] != ["install"]:
            return "Neste nó, o apt só entende update e install."
        saida = []
        for p in a[1:]:
            m = re.fullmatch(r"linux-headers-(.+)", p)
            if m and m.group(1) in (K1, K2, "generic"):
                k = K2 if m.group(1) == "generic" else m.group(1)
                if k in self.headers and (p != "linux-headers-generic" or self.meta_headers):
                    saida.append(f"{p} is already the newest version.")
                    continue
                self.headers.add(k)
                self.meta_headers |= p == "linux-headers-generic"
                saida.append(f"Setting up {p} ...\n/etc/kernel/header_postinst.d/dkms:\n{self.compilar()}".rstrip())
            elif p.startswith(("nvidia-", "libnvidia-")):
                saida.append(f"{p} is already the newest version ({NOVA}).")
            else:
                saida.append(f"E: Unable to locate package {p}")
        return "\n".join(saida)
    c_apt_get = c_apt

    def c_apt_mark(self, a):
        if a[:1] == ["showhold"]:
            return "\n".join(sorted(self.hold))
        if a[:1] == ["hold"]:
            self.hold |= set(a[1:])
            return "\n".join(f"{p} set on hold." for p in a[1:])
        if a[:1] == ["unhold"]:
            self.hold -= set(a[1:])
            return "\n".join(f"Canceled hold on {p}." for p in a[1:])
        return "uso: apt-mark hold|unhold|showhold PACOTE"

    def c_reboot(self, a):
        aviso = ""
        if self.treino:
            self.treino, self.checkpoint = False, False
            aviso = "[treino.py] não terminou de salvar a tempo. Perdidas 5 horas de treino.\n"
        self.kernel, self.carregados = K2, {}
        self.persistenced = self.carregar()
        self.log = [f"Linux version {K2}"]
        self.log.append(f"NVRM: loading NVIDIA UNIX x86_64 Kernel Module  {NOVA}" if self.carregados
                        else "systemd-modules-load[402]: Failed to find module 'nvidia'")
        return aviso + f"... reiniciando ...\nDe volta. Kernel {K2}."

    def c_verificar(self, a):
        testes = [
            (self.driver_ok(), "o nvidia-smi funciona agora"),
            (self.checkpoint is True, "o treino parou com o checkpoint salvo"),
            (self.compilados.get(K2) == NOVA, "a GPU continua funcionando depois do próximo reboot"),
            ("nvidia-driver-535" in self.hold, "o driver não será atualizado sozinho de novo"),
        ]
        L = [f"  {'ok    ' if ok else 'falta '}  {t}" for ok, t in testes]
        n = sum(not ok for ok, _ in testes)
        L.append("\nIncidente resolvido." if not n else f"\nAinda falta: {n}")
        if self.checkpoint is False:
            L.append("O treino já foi perdido nesta tentativa. Saia e abra o nó de novo para recomeçar.")
        self.resolvido = not n
        return "\n".join(L)

    # ---------- interpretador ----------
    def rodar(self, linha):
        saidas = []
        for parte in re.split(r"&&|;", linha):
            partes = [p.strip() for p in parte.split("|")]
            texto = self.um(partes[0])
            for f in partes[1:]:
                try:
                    f = shlex.split(f)
                except ValueError:
                    f = []
                if f[:1] == ["grep"] and len(f) > 1:
                    padrao = f[-1].lower()
                    texto = "\n".join(l for l in texto.splitlines() if padrao in l.lower())
                elif f[:1] in (["head"], ["tail"], ["less"], ["more"], ["sort"]):
                    pass
                else:
                    texto = "Depois de |, este nó só entende grep."
            if texto:
                saidas.append(texto)
        return "\n".join(saidas)

    def um(self, cmd):
        cmd = cmd.replace("$(uname -r)", self.kernel).replace("`uname -r`", self.kernel)
        try:
            a = shlex.split(cmd, comments=True)
        except ValueError:
            return "Não entendi as aspas."
        while a and a[0] == "sudo":
            a = a[1:]
        if not a:
            return ""
        f = getattr(self, "c_" + a[0].split("/")[-1].replace("-", "_"), None)
        return f(a[1:]) if f else f"{a[0]}: este nó simulado não tem esse comando. Digite ajuda."


def main():
    no, terminal = No(), sys.stdin.isatty()
    no.resolvido = False
    print("Nó gpu-01 (simulado). Digite ajuda para ver os comandos.\n")
    while True:
        try:
            linha = input("gpu-01$ ")
        except (EOFError, KeyboardInterrupt):
            print()
            break
        if not terminal:
            print(linha)
        if linha.strip() in ("sair", "exit", "quit"):
            break
        saida = no.rodar(linha)
        if saida:
            print(saida)
    sys.exit(0 if no.resolvido else 1)


if __name__ == "__main__":
    main()
