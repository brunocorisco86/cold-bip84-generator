# SeedAegis — Guia de Manutenção e Publicação no AUR

Pacote estável: **`seedaegis`** (`arch=('any')`, build 100% a partir do código-fonte da tag no GitHub).

## 1. Pré-requisitos (uma única vez)

1. Criar conta em <https://aur.archlinux.org/> e cadastrar sua chave pública SSH Ed25519 (`~/.ssh/id_ed25519_aur.pub`).
2. Adicionar em `~/.ssh/config`:
   ```sshconfig
   Host aur.archlinux.org
     IdentityFile ~/.ssh/id_ed25519_aur
     User aur
   ```

## 2. Atualizando o `sha256sums` real após `git push` da tag

Antes de enviar para o AUR, **nunca deixe `SKIP`** em `sha256sums`. Após fazer `git push origin main v0.4.0` no GitHub:

```bash
cd packaging/aur
curl -sL https://github.com/brunocorisco86/seedaegis/archive/refs/tags/v0.4.0.tar.gz | sha256sum
```

Substitua `SKIP` em `PKGBUILD` e `.SRCINFO` pelo hash obtido (ou rode `updpkgsums && makepkg --printsrcinfo > .SRCINFO` em um sistema Arch Linux).

## 3. Validação em Container Arch Linux Limpo

```bash
bash scripts/test_aur_docker.sh
```

## 4. Publicação no AUR (`ssh://aur@aur.archlinux.org/seedaegis.git`)

```bash
git clone ssh://aur@aur.archlinux.org/seedaegis.git /tmp/aur-seedaegis
cp packaging/aur/PKGBUILD packaging/aur/seedaegis.install packaging/aur/.SRCINFO /tmp/aur-seedaegis/
cd /tmp/aur-seedaegis
git add PKGBUILD seedaegis.install .SRCINFO
git commit -m "seedaegis 0.4.0-1"
git push origin master
```
