Name:           seedaegis
Version:        0.4.1
Release:        1%{?dist}
Summary:        100% Offline Bitcoin BIP84 Cold Wallet & Air-Gap Switch

License:        MIT
URL:            https://github.com/brunocorisco86/seedaegis
Source0:        %{name}-%{version}.tar.gz

BuildArch:      noarch

BuildRequires:  python3-devel
BuildRequires:  python3-pip
BuildRequires:  python3-setuptools
BuildRequires:  python3-wheel
BuildRequires:  pyproject-rpm-macros
BuildRequires:  desktop-file-utils
BuildRequires:  libappstream-glib

Requires:       python3
Requires:       python3-gobject
Requires:       gtk4
Requires:       libadwaita
Requires:       python3-qrcode
Requires:       NetworkManager
Requires:       util-linux
Requires:       hicolor-icon-theme

%description
SeedAegis (bip84-offline-vault) is a 100% offline Bitcoin BIP84 (Native SegWit
bc1q...) cold wallet generator with steel-ready 0001-2048 numeric indices,
6-axis mathematical entropy auditing, active Linux Air-Gap Switch, and
redundant USB backup verification.

%prep
%autosetup -n %{name}-%{version}

%build
%pyproject_wheel

%install
%pyproject_install
%pyproject_save_files bip84_vault

install -Dm644 packaging/appimage/bip84-vault.desktop \
    %{buildroot}%{_datadir}/applications/io.github.brunocorisco86.seedaegis.desktop
# Ajusta Exec=AppRun (AppImage) para o binario instalado no sistema
sed -i 's|^Exec=.*|Exec=bip84-vault|' \
    %{buildroot}%{_datadir}/applications/io.github.brunocorisco86.seedaegis.desktop
desktop-file-validate \
    %{buildroot}%{_datadir}/applications/io.github.brunocorisco86.seedaegis.desktop

install -Dm644 packaging/flatpak/io.github.brunocorisco86.seedaegis.metainfo.xml \
    %{buildroot}%{_datadir}/metainfo/io.github.brunocorisco86.seedaegis.metainfo.xml

install -Dm644 src/bip84_vault/assets/icons/hicolor/256x256/apps/io.github.brunocorisco86.seedaegis.png \
    %{buildroot}%{_datadir}/icons/hicolor/256x256/apps/io.github.brunocorisco86.seedaegis.png
install -Dm644 src/bip84_vault/assets/icons/hicolor/512x512/apps/io.github.brunocorisco86.seedaegis.png \
    %{buildroot}%{_datadir}/icons/hicolor/512x512/apps/io.github.brunocorisco86.seedaegis.png

for svg in src/bip84_vault/assets/icons/hicolor/scalable/apps/*.svg; do
    install -Dm644 "$svg" \
        "%{buildroot}%{_datadir}/icons/hicolor/scalable/apps/$(basename "$svg")"
done

%files -f %{pyproject_files}
%license LICENSE
%doc README.md README.pt-BR.md CHANGELOG.md
%{_bindir}/bip84-vault
%{_datadir}/applications/io.github.brunocorisco86.seedaegis.desktop
%{_datadir}/metainfo/io.github.brunocorisco86.seedaegis.metainfo.xml
%{_datadir}/icons/hicolor/256x256/apps/io.github.brunocorisco86.seedaegis.png
%{_datadir}/icons/hicolor/512x512/apps/io.github.brunocorisco86.seedaegis.png
%{_datadir}/icons/hicolor/scalable/apps/*.svg

%changelog
* Tue Dec 08 2026 Bruno Conter <bconter@outlook.com> - 0.4.1-1
- Release 0.4.1: Persistent glowing Air-Gap LED & status indicator in the HeaderBar visible across all tabs (5 languages)

* Tue Dec 08 2026 Bruno Conter <bconter@outlook.com> - 0.4.0-1
- Release 0.4.0: 4th GTK4 tab (Quantum Exposure & Address Reuse Audit via zpub), zpub entropy health, 1-by-1 live Esplora/Tor streaming, ELI5 report, and Watch-Only migration plan

* Tue Dec 08 2026 Bruno Conter <bconter@outlook.com> - 0.3.0-1
- Initial Fedora COPR RPM packaging for SeedAegis 0.3.0
