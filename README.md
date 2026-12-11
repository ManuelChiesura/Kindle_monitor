# Kindle E-Ink Monitor

Generates and sends a 600x800, 16-tone grayscale dashboard to a rooted Kindle
over SSH. It also supports a slideshow of PNG, JPG, JPEG, BMP, GIF, and WEBP
images.

## Credits and Kindle preparation

This project does not modify or jailbreak the Kindle automatically. Kindle
root access, package installation, and SSH or FBInk support must be prepared
before running the monitor.

- [KindleModding](https://kindlemodding.org/) — jailbreak guide and community.
  Start with the [jailbreaking page](https://kindlemodding.org/jailbreaking/)
  and use the matching jailbreak wizard for the exact Kindle model and
  firmware.
- [MobileRead Forums](https://www.mobileread.com/forums/) — Kindle modification
  documentation and the original community for USBNetwork and package tools.
- [NiLuJe / FBInk](https://github.com/NiLuJe/FBInk) — image rendering utility
  for supported Kindle displays.

Jailbreaking and modifying a Kindle vary by model and firmware. Read the
warnings in the official guides and verify every step for your exact device.
Always back up important data and do not use instructions intended for a
different Kindle model.

## Setup

```powershell
python -m venv .venv
.\\.venv\\Scripts\\Activate.ps1
python -m pip install -r requirements.txt
```

Copy `.env.example` to `.env`, then set the Kindle IP address and SSH key path.
Environment variables can also be set in the terminal:

```powershell
$env:KINDLE_IP="192.168.1.100"
$env:KINDLE_SSH_KEY="$HOME\\.ssh\\id_ed25519_kindle"
$env:INTERVAL_SECONDS="10"
```

### Kindle SSH key

The project uses an **OpenSSH private key**. Store it outside the repository,
for example:

```text
Windows: C:\Users\<username>\.ssh\id_ed25519_kindle
Linux:   ~/.ssh/id_ed25519_kindle
macOS:   ~/.ssh/id_ed25519_kindle
```

Generate the key with:

```powershell
ssh-keygen -t ed25519 -f "$HOME\.ssh\id_ed25519_kindle"
```

Never copy the private key into the project or upload
`id_ed25519_kindle` or another private key to GitHub.

Set the absolute private-key path in `.env`:

```dotenv
KINDLE_IP=192.168.1.100
KINDLE_SSH_KEY=C:\Users\<username>\.ssh\id_ed25519_kindle
INTERVAL_SECONDS=10
```

On Windows, use the built-in OpenSSH client or add its directory to `PATH`.
If the key is protected by a passphrase, make sure `ssh-agent` can unlock it
before starting the monitor.

The **public key** must also be copied to the Kindle; keeping only the private
key on the PC is not enough.

Not every Kindle SSH server uses the same key compatibility or storage layout.
Many jailbreak and USBNetwork setups use **Dropbear**, not OpenSSH `sshd`.
Therefore, `sshd_config` does not control these installations and Dropbear
usually looks for keys in `/mnt/us/usbnet/etc/authorized_keys`, with
`/root/.ssh/authorized_keys` as another possible location.

#### 1. Copy the authorized key on the Kindle

Connect to the Kindle as root and remount the system filesystem read-only
before copying the key into the USBNetwork area:

```powershell
ssh root@<kindle-ip>
mntroot rw
cp /root/.ssh/authorized_keys /mnt/us/usbnet/etc/authorized_keys
chmod 600 /mnt/us/usbnet/etc/authorized_keys
mntroot ro
```

Verify the file and permissions:

```sh
ls -la /mnt/us/usbnet/etc/authorized_keys
wc -l /mnt/us/usbnet/etc/authorized_keys
```

The file must exist, not be empty, and normally use `-rw-------` permissions.

#### 2. Use RSA if Ed25519 is not accepted

Older Dropbear builds often do not accept Ed25519 keys. If
`Permission denied (publickey)` continues after configuring the key, generate
an RSA key on Windows:

```bat
ssh-keygen -t rsa -b 4096 -f "C:\Users\<username>\.ssh\id_rsa_kindle" -N ""
type "C:\Users\<username>\.ssh\id_rsa_kindle.pub"
```

The output must be one line beginning with `ssh-rsa`. Add that public line to
both locations when required by the specific Kindle setup:

```text
/mnt/us/usbnet/etc/authorized_keys
/root/.ssh/authorized_keys
```

For `/root/.ssh/authorized_keys`, use `mntroot rw`, copy or edit the file,
set it to mode `600`, and return to read-only mode with `mntroot ro`.
Do not copy the private key to the Kindle.

#### 3. Test the key

Test RSA without being prompted for a password:

```bat
ssh -i "C:\Users\<username>\.ssh\id_rsa_kindle" -o BatchMode=yes root@<kindle-ip> "echo OK"
```

If the result is `OK`, key authentication is working. A successful result also
means Dropbear accepted the public key and found it in the configured
authorized-key file.

## Images

Place optional slideshow images in `assets/`. Names are sorted alphabetically,
so numeric prefixes control the frame order:

```text
assets/01-first.png
assets/02-second.png
assets/03-third.png
```

The script fills the right-hand panel and converts the complete portrait
output to exactly 16 grayscale levels.

## Kindle-specific dimensions

This repository was tested and developed primarily for the **8th-generation
Kindle example size of 600x800 portrait pixels**. Kindle models and firmware
builds can expose different screen resolutions. Set the actual portrait output
size in `.env`:

```dotenv
SCREEN_WIDTH=600
SCREEN_HEIGHT=800
```

`SCREEN_WIDTH` is the final horizontal size after rotation and
`SCREEN_HEIGHT` is the final vertical size. The script automatically derives
the temporary landscape canvas from these values.

Do not assume these values are identical for every Kindle. Confirm the
resolution and rotation behavior for the exact model and jailbreak/build before
publishing. Some models use different framebuffer dimensions or require a
different final orientation. The dashboard cards, fonts, and margins currently
use fixed pixel positions and may need proportional adjustments for resolutions
far from 600x800.

## Run

Test the SSH connection:

```powershell
python kindle_ssh_check.py
```

Start the monitor and slideshow:

```powershell
python monitor_loop.py
```
