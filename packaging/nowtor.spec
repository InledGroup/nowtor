%global debug_package %{nil}

Name:           nowtor
Version:        %{?_version}%{!?_version:0.1.0}
Release:        1%{?dist}
Summary:        Simple GTK4 toggle app for Transparent Tor Proxy (TTP)

License:        MIT
URL:            https://onyks-os.github.io/ttp/
BuildArch:      noarch

BuildRequires:  python3 >= 3.12
BuildRequires:  python3-pip
BuildRequires:  python3-wheel
BuildRequires:  python3-installer
BuildRequires:  python3-hatchling

Requires:       python3 >= 3.12
Requires:       python3-gobject
Requires:       gtk4
Requires:       python3-typer
Requires:       python3-rich
Requires:       python3-stem
Requires:       tor
Requires:       nftables
Requires:       polkit

%description
NowTor provides a single large button in GTK4 to start and stop
Transparent Tor Proxy (TTP) and view its current status.

%prep
rm -rf %{_builddir}/nowtor-src
cp -a %{_sourcedir}/nowtor-src %{_builddir}/nowtor-src

%build
cd %{_builddir}/nowtor-src
mkdir -p %{_builddir}/wheels
python3 -m pip download --no-deps --dest %{_builddir}/wheels "transparent-tor-proxy>=0.5.2"
python3 -m pip wheel --no-deps --no-build-isolation --wheel-dir %{_builddir}/wheels .

%install
for whl in %{_builddir}/wheels/*.whl; do
  python3 -m installer --destdir=%{buildroot} --prefix=/usr "$whl"
done
install -Dm644 %{_builddir}/nowtor-src/packaging/nowtor.desktop %{buildroot}%{_datadir}/applications/io.github.nowtor.App.desktop
install -Dm644 %{_builddir}/nowtor-src/src/nowtor/assets/nowtor.png %{buildroot}%{_datadir}/icons/hicolor/256x256/apps/nowtor.png

%files
%{_bindir}/nowtor
%{_bindir}/ttp
%{python3_sitelib}/nowtor*
%{python3_sitelib}/ttp*
%{python3_sitelib}/transparent_tor_proxy*
%{_datadir}/applications/io.github.nowtor.App.desktop
%{_datadir}/icons/hicolor/256x256/apps/nowtor.png
