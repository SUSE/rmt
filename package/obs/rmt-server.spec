#
# spec file for package rmt-server
#
# Copyright (c) 2025 SUSE LLC
#
# All modifications and additions to the file contributed by third parties
# remain the property of their copyright owners, unless otherwise agreed
# upon. The license for this file, and modifications and additions to the
# file, is the same license as for the pristine package itself (unless the
# license for the pristine package is not an Open Source License, in which
# case the license is the MIT License). An "Open Source License" is a
# license that conforms to the Open Source Definition (Version 1.9)
# published by the Open Source Initiative.

# Please submit bugfixes or comments via https://bugs.opensuse.org/
#


%define app_dir      %{_datadir}/rmt
%define lib_dir      %{_libdir}/rmt
%define data_dir     %{_sharedstatedir}/rmt
%define conf_dir     %{_sysconfdir}/rmt
%define script_dir   %{_libexecdir}/rmt
%define rmt_user     _rmt
%define rmt_group    nginx

# SLE 15 SP7 and newer, and SLES/Leap 16+ support Ruby 3.4
# Factory/Tumbleweed uses default (currently Ruby 4.0)
%if (0%{?sle_version} >= 150700) || ((0%{?suse_version} >= 1600) && (0%{?suse_version} != 1699))
%define rb_build_versions     ruby34
%define rb_build_ruby_abis    ruby:3.4.0
%define ruby_version          ruby3.4
%else
# Only build for the distribution default Ruby version
%define rb_build_versions     %{rb_default_ruby}
%define rb_build_ruby_abis    %{rb_default_ruby_abi}
%define ruby_version          %{rb_default_ruby_suffix}
%endif

# disabling dwz for now, as it is not available in SLE15
# related bugzilla https://bugzilla.suse.com/show_bug.cgi?id=1180984
%undefine _find_debuginfo_dwz_opts

Name:           rmt-server
Version:        3.2.0
Release:        0
Summary:        Repository mirroring tool and registration proxy for SCC
License:        GPL-2.0-or-later
Group:          Productivity/Networking/Web/Proxy
URL:            https://software.opensuse.org/package/rmt-server
Source0:        %{name}-%{version}.tar.bz2
Source1:        %{name}-rpmlintrc
Source2:        rmt.conf
Source3:        rmt-cli.8.gz
Source4:        rmt-valkey.tmpfiles
Source5:        rmt.conf.5.gz
# extra rpmlintrc filters only applicable to SLE 15 SP7
%if 0%{?suse_version} < 1600
Source99:       %{name}-rpmlintrc.sle15sp7
%endif
BuildRequires:  %{ruby_version}
BuildRequires:  %{ruby_version}-devel
BuildRequires:  chrpath
BuildRequires:  fdupes
BuildRequires:  gcc
BuildRequires:  libcurl-devel
BuildRequires:  libffi-devel
BuildRequires:  libmysqlclient-devel
BuildRequires:  libxml2-devel
BuildRequires:  libxslt-devel
BuildRequires:  libyaml-devel
BuildRequires:  sqlite-devel
BuildRequires:  valkey
BuildRequires:  pkgconfig(systemd)
# Only require ansible build dependencies when building ansible subpackage (SLES/Leap 16+ and Tumbleweed)
%if 0%{?suse_version} >= 1600
BuildRequires:  ansible >= 11
%endif
# SLE 16 uses SELinux: allow nginx to connect to RMT on port 4224 (bsc#1289444)
%if 0%{?suse_version} >= 1600
%global selinuxbooleans httpd_can_connect_rmt=1
# Provides the macros only. No runtime requires: the scriptlets skip hosts without semanage.
BuildRequires:  selinux-policy
%endif
Requires:       gpg2
Recommends:     mariadb
Recommends:     nginx
# The config is not really required by rmt-server, but by nginx ...
Requires:       rmt-server-configuration
Requires(post): %{ruby_version}
Requires(pre):  shadow
Requires(post): timezone
Requires(post): util-linux
Conflicts:      yast2-rmt < 1.0.3
Recommends:     rmt-server-config
# yast dependencies only relevant for SLE 15 SP7 build
%if 0%{?suse_version} < 1600
Recommends:     yast2-rmt >= 1.3.0
%endif
Provides:       user(%{rmt_user})
# Does not build for i586 and s390 and is not supported on those architectures
ExcludeArch:    %{ix86} s390
%{systemd_ordering}

%description
This package provides a mirroring tool for RPM repositories and a registration
proxy for the SUSE Customer Center (SCC).

As registration is required for SUSE products, the registration proxy allows
one to register SUSE products within a private network.

It's possible to mirror SUSE, as well as openSUSE and other RPM repositories.
SCC organization credentials are required to synchronize SUSE products,
subscription information, and to mirror SUSE repositories.

RMT supersedes the main functionality of SMT in SLES 15.

%package config
Summary:        RMT default configuration
Group:          Productivity/Networking/Web/Proxy
Requires:       rmt-server = %version
Provides:       rmt-server-configuration
Conflicts:      rmt-server-configuration

%description config
Default nginx configuration for RMT.

%package pubcloud
Summary:        RMT pubcloud extensions
Group:          Productivity/Networking/Web/Proxy
Requires:       rmt-server = %version
Recommends:     valkey
Provides:       rmt-server-configuration
Conflicts:      rmt-server-configuration

%description pubcloud
This package extends the basic RMT functionality with capabilities
required for public cloud environments.

# Ansible subpackage only for SLES/Leap 16+ and Tumbleweed
%if 0%{?suse_version} >= 1600
%package -n ansible-rmt-server
Summary:        Ansible playbook for RMT deployment
Group:          Development/Tools/Other
BuildArch:      noarch
License:        GPL-2.0-or-later
URL:            https://github.com/SUSE/rmt

Requires:       ansible >= 11
Requires:       python3dist(pymysql)
Requires:       rmt-server = %version

%description -n ansible-rmt-server
Ansible playbook and roles for automated deployment and configuration
of RMT server. Includes SSL certificate generation, database setup,
and nginx configuration.
%endif

%prep
cp -p %{SOURCE2} .
# append SLE 15 SP7 specific rpmlintrc filters
%if 0%{?suse_version} < 1600
cat %{SOURCE99} >> %{SOURCE1}
%endif

%setup -q
sed -i '1 s|/usr/bin/env\ ruby|/usr/bin/ruby.%{ruby_version}|' bin/*
# Set the version of bundler available within the build environment instead
# of expect a hardcoded version. This ensures we bundle with the available version of bundler no matter which version available
# NOTE: This relies on the fact that the lock file format does not change between bundler versions (which is not yet the case)
sed -i "/^BUNDLED WITH$/{n;s/[0-9.]\+/$(bundle.%{ruby_version} --version | grep -oE '([0-9]+\.?){3}')/}" Gemfile.lock

%build
bundle.%{ruby_version} config build.nio4r --with-cflags='%{optflags} -Wno-return-type'
bundle.%{ruby_version} config set deployment 'true'
bundle.%{ruby_version} config set without 'test development'
bundle.%{ruby_version} install %{?jobs:--jobs %{jobs}}

%install
mkdir -p %{buildroot}%{data_dir}
mkdir -p %{buildroot}%{lib_dir}
mkdir -p %{buildroot}%{app_dir}
mkdir -p %{buildroot}%{conf_dir}/ssl
mkdir -p %{buildroot}%{data_dir}/regsharing

mv tmp %{buildroot}%{data_dir}
mkdir %{buildroot}%{data_dir}/public
mv public/repo %{buildroot}%{data_dir}/public/
mv public/suma %{buildroot}%{data_dir}/public/
mv vendor %{buildroot}%{lib_dir}

cp -ar . %{buildroot}%{app_dir}
ln -s %{data_dir}/tmp %{buildroot}%{app_dir}/tmp
mkdir -p %{buildroot}%{_bindir}
ln -sr %{buildroot}%{app_dir}/bin/rmt-cli %{buildroot}%{_bindir}
ln -sr %{buildroot}%{app_dir}/bin/sidekiq %{buildroot}%{_bindir}
ln -sr %{buildroot}%{app_dir}/bin/rmt-data-import %{buildroot}%{_bindir}
ln -sr %{buildroot}%{app_dir}/bin/rmt-test-regsharing %{buildroot}%{_bindir}
ln -sr %{buildroot}%{app_dir}/bin/rmt-manual-instance-verify %{buildroot}%{_bindir}
install -D -m 644 %{_sourcedir}/rmt-cli.8.gz %{buildroot}%{_mandir}/man8/rmt-cli.8.gz
install -D -m 644 %{_sourcedir}/rmt.conf.5.gz %{buildroot}%{_mandir}/man5/rmt.conf.5.gz

# systemd
mkdir -p %{buildroot}%{_unitdir}

install -m 444 package/files/systemd/rmt-server-mirror.timer %{buildroot}%{_unitdir}
install -m 444 package/files/systemd/rmt-server-sync.timer %{buildroot}%{_unitdir}
install -m 444 package/files/systemd/rmt-server-systems-scc-sync.timer %{buildroot}%{_unitdir}
install -m 444 package/files/systemd/rmt-uptime-cleanup.timer %{buildroot}%{_unitdir}

install -m 444 package/files/systemd/rmt-server-mirror.service %{buildroot}%{_unitdir}
install -m 444 package/files/systemd/rmt-server-sync.service %{buildroot}%{_unitdir}
install -m 444 package/files/systemd/rmt-server-systems-scc-sync.service %{buildroot}%{_unitdir}
install -m 444 package/files/systemd/rmt-server.service %{buildroot}%{_unitdir}
install -m 444 package/files/systemd/rmt-server.target %{buildroot}%{_unitdir}
install -m 444 package/files/systemd/rmt-server-migration.service %{buildroot}%{_unitdir}
install -m 444 package/files/systemd/rmt-uptime-cleanup.service %{buildroot}%{_unitdir}
install -m 444 package/files/systemd/rmt-sidekiq.service %{buildroot}%{_unitdir}
install -m 444 package/files/systemd/rmt-valkey.service %{buildroot}%{_unitdir}

install -m 444 engines/registration_sharing/package/rmt-server-regsharing.service %{buildroot}%{_unitdir}
install -m 444 engines/registration_sharing/package/rmt-server-regsharing.timer %{buildroot}%{_unitdir}
install -m 444 engines/registration_sharing/package/rmt-server-trim-cache.service %{buildroot}%{_unitdir}
install -m 444 engines/registration_sharing/package/rmt-server-trim-cache.timer %{buildroot}%{_unitdir}

mkdir -p %{buildroot}%{_sbindir}
ln -fs service %{buildroot}%{_sbindir}/rcrmt-server
ln -fs service %{buildroot}%{_sbindir}/rcrmt-server-migration
ln -fs service %{buildroot}%{_sbindir}/rcrmt-server-mirror
ln -fs service %{buildroot}%{_sbindir}/rcrmt-server-sync
ln -fs service %{buildroot}%{_sbindir}/rcrmt-server-systems-scc-sync
ln -fs service %{buildroot}%{_sbindir}/rcrmt-uptime-cleanup

ln -fs service %{buildroot}%{_sbindir}/rcrmt-server-regsharing
ln -fs service %{buildroot}%{_sbindir}/rcrmt-server-trim-cache
ln -fs service %{buildroot}%{_sbindir}/rcrmt-valkey
ln -fs service %{buildroot}%{_sbindir}/rcrmt-sidekiq

mkdir -p %{buildroot}%{_sysconfdir}
mv %{_builddir}/rmt.conf %{buildroot}%{_sysconfdir}/rmt.conf

# valkey
install -D -m 644 package/files/valkey-6380.conf %{buildroot}%{_sysconfdir}/valkey/6380.conf
install -D -m 644 %{SOURCE4} %{buildroot}%{_tmpfilesdir}/rmt-valkey.conf

# nginx
install -D -m 644 package/files/nginx/nginx-http.conf %{buildroot}%{_sysconfdir}/nginx/vhosts.d/rmt-server-http.conf
install -D -m 644 package/files/nginx/nginx-https.conf %{buildroot}%{_sysconfdir}/nginx/vhosts.d/rmt-server-https.conf

install -D -m 644 package/files/nginx-pubcloud/nginx-http.conf %{buildroot}%{_sysconfdir}/nginx/vhosts.d/rmt-server-pubcloud-http.conf
install -D -m 644 package/files/nginx-pubcloud/nginx-https.conf %{buildroot}%{_sysconfdir}/nginx/vhosts.d/rmt-server-pubcloud-https.conf
install -D -m 644 package/files/nginx-pubcloud/auth-handler.conf %{buildroot}%{_sysconfdir}/nginx/rmt-auth.d/auth-handler.conf
install -D -m 644 package/files/nginx-pubcloud/auth-location.conf %{buildroot}%{_sysconfdir}/nginx/rmt-auth.d/auth-location.conf

# ansible playbook (SLES/Leap 16+ only)
%if 0%{?suse_version} >= 1600
mkdir -p %{buildroot}%{_datadir}/ansible/rmt
cp -r ansible/* %{buildroot}%{_datadir}/ansible/rmt/
%endif

sed -i -e '/BUNDLE_PATH: .*/cBUNDLE_PATH: "\/usr\/lib64\/rmt\/vendor\/bundle\/"' \
    -e 's/^BUNDLE_JOBS: .*/BUNDLE_JOBS: "1"/' \
    %{buildroot}%{app_dir}/.bundle/config

# supportconfig plugin
mkdir -p %{buildroot}%{_libexecdir}/supportconfig/plugins
install -D -m 544 support/rmt %{buildroot}%{_libexecdir}/supportconfig/plugins/rmt

# Directory permission update script
mkdir -p %{buildroot}%{script_dir}
install -D -m 544 package/files/update_rmt_app_dir_permissions.sh %{buildroot}%{script_dir}/update_rmt_app_dir_permissions.sh

# bash completion
install -D -m 644 package/files/rmt-cli_bash-completion.sh %{buildroot}%{_datadir}/bash-completion/completions/rmt-cli

install -D -m 644 package/files/rmt-server.reg %{buildroot}%{_sysconfdir}/slp.reg.d/rmt-server.reg

# cleanup of /usr/bin/env commands
grep -rl '/usr/bin/env ruby' %{buildroot}%{lib_dir}/vendor/bundle/ruby | xargs \
    sed -i -e 's@/usr/bin/env ruby\.@/usr/bin/ruby.@g' \
    -e 's@/usr/bin/env ruby@/usr/bin/ruby.%{ruby_version}@g'
grep -rl '/usr/bin/env -S ruby' %{buildroot}%{lib_dir}/vendor/bundle/ruby | xargs \
    sed -i -e 's@/usr/bin/env -S ruby@/usr/bin/ruby.%{ruby_version}@g'
grep -rl '/usr/bin/env bash' %{buildroot}%{lib_dir}/vendor/bundle/ruby | xargs \
    sed -i -e 's@/usr/bin/env bash@/bin/bash@g'

# Drop 'BUNDLED WITH' line from Gemfile.lock. It causes trouble when the Gemfile.lock
# was created with a different major version than the distribution's bundler.
sed -i '/BUNDLED WITH/{N;d;}' %{buildroot}%{app_dir}/Gemfile.lock

# Drop warning "Nokogiri was built against libxml version x, but has dynamically y"
# Because we cannot control which libxml version is installed on the system
sed -i 's|warnings << "Nokogiri was built|# warnings << "Nokogiri was built|' %{buildroot}%{lib_dir}/vendor/bundle/ruby/*/gems/nokogiri-*/lib/nokogiri/version/info.rb

# cleanup unneeded files
find %{buildroot}%{lib_dir} "(" -name "*.c" -o -name "*.h" -o -name .keep ")" -delete
find %{buildroot}%{app_dir} -name .keep -delete
find %{buildroot}%{data_dir} -name .keep -delete
rm -r  %{buildroot}%{lib_dir}/vendor/bundle/ruby/[234].*.0/cache
rm -rf %{buildroot}%{lib_dir}/vendor/cache
rm -rf %{buildroot}%{lib_dir}/vendor/bundle/ruby/*/gems/*/doc
rm -rf %{buildroot}%{lib_dir}/vendor/bundle/ruby/*/gems/*/examples
rm -rf %{buildroot}%{lib_dir}/vendor/bundle/ruby/*/gems/*/samples
rm -rf %{buildroot}%{lib_dir}/vendor/bundle/ruby/*/gems/*/test
rm -rf %{buildroot}%{lib_dir}/vendor/bundle/ruby/*/gems/*/ports
rm -rf %{buildroot}%{lib_dir}/vendor/bundle/ruby/*/gems/*/ext
rm -rf %{buildroot}%{lib_dir}/vendor/bundle/ruby/*/gems/*/bin
rm -rf %{buildroot}%{lib_dir}/vendor/bundle/ruby/*/gems/*/spec
rm -f %{buildroot}%{lib_dir}/vendor/bundle/ruby/*/gems/*/.gitignore
rm -f %{buildroot}%{lib_dir}/vendor/bundle/ruby/*/extensions/*/*/*/gem_make.out
rm -f %{buildroot}%{lib_dir}/vendor/bundle/ruby/*/extensions/*/*/*/mkmf.log
find %{buildroot}%{lib_dir}/vendor/bundle/ruby/*/gems/yard*/ -type f -exec chmod 644 -- {} +
find %{buildroot} -perm -0002 "(" -type f -o -type d ")" -exec chmod o-w {} +

%fdupes %{buildroot}/%{lib_dir}
%fdupes %{buildroot}/%{app_dir}

# drop custom rpath from native gems
chrpath -d %{buildroot}%{lib_dir}/vendor/bundle/ruby/*/gems/mysql2-*/lib/mysql2/mysql2.so
chrpath -d %{buildroot}%{lib_dir}/vendor/bundle/ruby/*/extensions/*/*/mysql2-*/mysql2/mysql2.so

%check
%if 0%{?suse_version} >= 1600
# Test ansible playbook syntax (only on SLES/Leap 16+, not Tumbleweed)
cd ansible
ansible-playbook --syntax-check tests/test_playbook.yml
ansible-playbook tests/test_playbook.yml
%endif

%files
%attr(0755,root,root) %{app_dir}
%exclude %{app_dir}/ansible/
%exclude %{app_dir}/engines/
%exclude %{app_dir}/package/
%attr(-,%{rmt_user},%{rmt_group}) %{data_dir}
# The post script creates these symlinks, not the install section, so that admins can relocate them (bsc#1188043).
# The ghost entries keep rpm from deleting them on upgrade.
%ghost %{app_dir}/public/repo
%ghost %{app_dir}/public/suma
%attr(-,%{rmt_user},%{rmt_group}) %{conf_dir}
%dir %{_libexecdir}/supportconfig
%dir %{_libexecdir}/supportconfig/plugins
%dir %{script_dir}

# The secrets file is created by running the initial rake tasks in the `post` section
%ghost %attr(0640,root,%{rmt_group}) %{app_dir}/config/secrets.yml.key
%ghost %attr(0640,root,%{rmt_group}) %{app_dir}/config/secrets.yml.enc

%dir %{_sysconfdir}/slp.reg.d
%config(noreplace) %attr(0640, %{rmt_user}, root) %{_sysconfdir}/rmt.conf
%config(noreplace) %{_sysconfdir}/slp.reg.d/rmt-server.reg

%{_mandir}/man8/rmt-cli.8%{?ext_man}
%{_mandir}/man5/rmt.conf.5%{?ext_man}
%{_bindir}/rmt-cli
%{_bindir}/rmt-data-import
%{_bindir}/sidekiq
%{_sbindir}/rcrmt-server
%{_sbindir}/rcrmt-server-migration
%{_sbindir}/rcrmt-server-sync
%{_sbindir}/rcrmt-server-mirror
%{_sbindir}/rcrmt-server-systems-scc-sync
%{_sbindir}/rcrmt-uptime-cleanup
%{_unitdir}/rmt-server.target
%{_unitdir}/rmt-server.service
%{_unitdir}/rmt-server-migration.service
%{_unitdir}/rmt-server-mirror.service
%{_unitdir}/rmt-server-mirror.timer
%{_unitdir}/rmt-server-sync.service
%{_unitdir}/rmt-server-sync.timer
%{_unitdir}/rmt-server-systems-scc-sync.service
%{_unitdir}/rmt-server-systems-scc-sync.timer
%{_unitdir}/rmt-uptime-cleanup.service
%{_unitdir}/rmt-uptime-cleanup.timer

%dir %{_datadir}/bash-completion/
%dir %{_datadir}/bash-completion/completions/
%{_datadir}/bash-completion/completions/rmt-cli

%{lib_dir}
%{_libexecdir}/supportconfig/plugins/rmt
%{script_dir}/update_rmt_app_dir_permissions.sh

%files config
%dir %{_sysconfdir}/nginx
%dir %{_sysconfdir}/nginx/vhosts.d
%config(noreplace) %{_sysconfdir}/nginx/vhosts.d/rmt-server-http.conf
%if 0%{?suse_version} >= 1600
# The Ansible playbook writes the HTTPS vhost with its certificates. Without them, nginx fails (bsc#1294644).
%ghost %config(noreplace) %{_sysconfdir}/nginx/vhosts.d/rmt-server-https.conf
%else
%config(noreplace) %{_sysconfdir}/nginx/vhosts.d/rmt-server-https.conf
%endif

%files pubcloud
%{_bindir}/rmt-test-regsharing
%{_bindir}/rmt-manual-instance-verify
%attr(-,root,root) %{app_dir}/engines/
%dir %{_sysconfdir}/nginx/rmt-auth.d/
%dir %attr(-,%{rmt_user},%{rmt_group}) %{data_dir}/regsharing
%exclude %{app_dir}/engines/registration_sharing/package/
%dir %{_sysconfdir}/nginx
%dir %{_sysconfdir}/nginx/vhosts.d
%config(noreplace) %{_sysconfdir}/nginx/vhosts.d/rmt-server-pubcloud-http.conf
%config(noreplace) %{_sysconfdir}/nginx/vhosts.d/rmt-server-pubcloud-https.conf
%config(noreplace) %{_sysconfdir}/nginx/rmt-auth.d/auth-handler.conf
%config(noreplace) %{_sysconfdir}/nginx/rmt-auth.d/auth-location.conf

# Valkey + Sidekiq files
%config(noreplace) %{_sysconfdir}/valkey/6380.conf
%{_tmpfilesdir}/rmt-valkey.conf
%ghost %attr(0750,valkey,valkey) %{_sharedstatedir}/valkey/6380
%{_unitdir}/rmt-sidekiq.service
%{_unitdir}/rmt-valkey.service
%{_sbindir}/rcrmt-valkey
%{_sbindir}/rcrmt-sidekiq

%{_sbindir}/rcrmt-server-regsharing
%{_sbindir}/rcrmt-server-trim-cache
%{_unitdir}/rmt-server-regsharing.service
%{_unitdir}/rmt-server-regsharing.timer
%{_unitdir}/rmt-server-trim-cache.service
%{_unitdir}/rmt-server-trim-cache.timer

%if 0%{?suse_version} >= 1600
%files -n ansible-rmt-server
%dir %{_datadir}/ansible
%dir %{_datadir}/ansible/rmt
%dir %{_datadir}/ansible/rmt/group_vars
%dir %{_datadir}/ansible/rmt/roles
%dir %{_datadir}/ansible/rmt/roles/rmt
%dir %{_datadir}/ansible/rmt/roles/rmt/tasks
%dir %{_datadir}/ansible/rmt/roles/rmt/templates
%dir %{_datadir}/ansible/rmt/roles/rmt/files
%dir %{_datadir}/ansible/rmt/roles/rmt/handlers
%dir %{_datadir}/ansible/rmt/roles/rmt/defaults
%dir %{_datadir}/ansible/rmt/roles/rmt/meta
%dir %{_datadir}/ansible/rmt/tests
%{_datadir}/ansible/rmt/site.yml
%{_datadir}/ansible/rmt/ansible.cfg
%{_datadir}/ansible/rmt/requirements.yml
%{_datadir}/ansible/rmt/roles/rmt/tasks/*.yml
%{_datadir}/ansible/rmt/roles/rmt/templates/*
%{_datadir}/ansible/rmt/roles/rmt/files/*
%{_datadir}/ansible/rmt/roles/rmt/handlers/*.yml
%{_datadir}/ansible/rmt/roles/rmt/defaults/*.yml
%{_datadir}/ansible/rmt/roles/rmt/meta/*.yml
%{_datadir}/ansible/rmt/tests/*.yml
%config(noreplace) %{_datadir}/ansible/rmt/group_vars/all.yml
%{_datadir}/ansible/rmt/group_vars/all.yml.example
%endif

%pre
getent group %{rmt_group} >/dev/null || %{_sbindir}/groupadd -r %{rmt_group}
getent passwd %{rmt_user} >/dev/null || \
	%{_sbindir}/useradd -g %{rmt_group} -s /bin/false -r \
	-c "user for RMT" %{rmt_user}
%service_add_pre rmt-server.target rmt-server.service rmt-server-migration.service rmt-server-mirror.service rmt-server-sync.service rmt-server-systems-scc-sync.service rmt-uptime-cleanup.service

%post
%service_add_post rmt-server.target rmt-server.service rmt-server-migration.service rmt-server-mirror.service rmt-server-sync.service rmt-server-systems-scc-sync.service rmt-uptime-cleanup.service

# Run only on install
if [ $1 -eq 1 ]; then
%if 0%{?suse_version} >= 1600
  echo "To complete the RMT configuration, install 'ansible-rmt-server' package and run:"
  echo "  cd /usr/share/ansible/rmt && ansible-playbook site.yml"
%else
  echo "Please run the YaST RMT module (or 'yast2 rmt' from the command line) to complete the configuration of your RMT"
%endif
fi

# Run only on upgrade
if [ $1 -eq 2 ]; then
  if [ -f %{app_dir}/ssl/rmt-ca.crt ]; then
    mv %{app_dir}/ssl/* %{conf_dir}/ssl
    echo "RMT SSL configuration has been moved to a new location: %{conf_dir}/ssl"
  fi
  if [ -f %{app_dir}/config/system_uuid ]; then
    mv %{app_dir}/config/system_uuid %{data_dir}/system_uuid
  fi
  bash %{script_dir}/update_rmt_app_dir_permissions.sh %{app_dir}

  echo "RMT database migration in progress. This could take some time."
  echo ""
  echo "To check current migration status:"
  echo "  systemctl status rmt-server-migration.service"
fi

if [ ! -e %{app_dir}/public/repo ]; then
 ln -ns %{data_dir}/public/repo %{app_dir}/public/repo
fi

if [ ! -e %{app_dir}/public/suma ]; then
 ln -ns %{data_dir}/public/suma %{app_dir}/public/suma
fi

%preun
%service_del_preun rmt-server.target rmt-server.service rmt-server-migration.service rmt-server-mirror.service rmt-server-sync.service rmt-server-systems-scc-sync.service rmt-uptime-cleanup.service

%postun
%service_del_postun rmt-server.target rmt-server.service rmt-server-migration.service rmt-server-mirror.service rmt-server-sync.service rmt-server-systems-scc-sync.service rmt-uptime-cleanup.service
%if 0%{?suse_version} >= 1600
# Runs on removal and upgrade: drops the reference of the old package. The
# macro restores the original value when the last reference is gone.
if command -v semanage >/dev/null 2>&1; then
%selinux_unset_booleans -s targeted %{selinuxbooleans}
fi
%endif

%posttrans
%if 0%{?suse_version} >= 1600
# Runs on install and upgrade, after the %%postun of the old package, so the
# macro reference count stays at one even if an earlier run skipped the boolean.
# It also runs after a selinux-policy update in the same transaction.
if semanage boolean -l 2>/dev/null | grep -q '^httpd_can_connect_rmt '; then
%selinux_set_booleans -s targeted %{selinuxbooleans}
elif selinuxenabled 2>/dev/null; then
  echo "WARNING: semanage is missing, or the SELinux policy does not know the boolean httpd_can_connect_rmt."
  echo "nginx cannot connect to RMT. Update selinux-policy, then run:"
  echo "  setsebool -P httpd_can_connect_rmt on"
fi
%endif

%posttrans config
# Don't fail if either systemd or nginx are not running
/usr/bin/systemctl try-reload-or-restart nginx.service || true

%pre pubcloud
%service_add_pre rmt-server-regsharing.service rmt-server-trim-cache.service rmt-valkey.service rmt-sidekiq.service

%post pubcloud
%service_add_post rmt-server-regsharing.service rmt-server-trim-cache.service rmt-valkey.service rmt-sidekiq.service
%tmpfiles_create %{_tmpfilesdir}/rmt-valkey.conf


%preun pubcloud
%service_del_preun rmt-server-regsharing.service rmt-server-trim-cache.service rmt-valkey.service rmt-sidekiq.service

%postun pubcloud
%service_del_postun rmt-server-regsharing.service rmt-server-trim-cache.service rmt-valkey.service rmt-sidekiq.service

%posttrans pubcloud
/usr/bin/systemctl try-restart rmt-server.service
# Don't fail if either systemd or nginx are not running
/usr/bin/systemctl try-reload-or-restart nginx.service || true

%changelog
