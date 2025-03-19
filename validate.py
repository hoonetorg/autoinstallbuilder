##FIXME: implement stuff from https://canonical-subiquity.readthedocs-hosted.com/en/latest/howto/autoinstall-validation.html
git clone https://github.com/canonical/subiquity.git && cd subiquity/
make install_deps
./scripts/validate-autoinstall-user-data <path-to-config>
