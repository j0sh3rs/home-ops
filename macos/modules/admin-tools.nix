# The admin user's interactive tooling, restored after the first switch's
# Homebrew "zap" removed everything installed by hand.
# Interactive CLI tools the admin uses day to day come from Homebrew, which
# tracks upstream releases closely. nixpkgs' 26.05 atuin (18.15) lagged the
# history DB's migrations and broke every shell start, so atuin, starship and
# ripgrep moved here from nixpkgs. Anything a system module needs at a fixed
# store path (age, git, jq in base.nix) stays in nixpkgs.
# Homebrew's zsh is installed but /bin/zsh remains the login shell.
{ pkgs, ... }:
{
  environment.systemPackages = with pkgs; [
    atmos
    awscli2
    fd
    fluxcd
    fzf
    gh
    hyperfine
    kubectl
    kubectx
    kubernetes-helm
  ];

  homebrew = {
    taps = [
      "oleksandrkrupko/debloat"
      "steipete/tap"
      "hashangit/omp-t3"
    ];
    brews = [
      "oleksandrkrupko/debloat/debloat"
      "steipete/tap/imsg"
      "actionlint"
      "age"
      "atuin"
      "autoconf"
      "automake"
      "bash"
      # bash-completion is the bash 3.2 line; @2 is the one for Homebrew's bash 5.
      "bash-completion@2"
      "bash-language-server"
      "cython"
      "gcc"
      "git"
      "git-extras"
      "hadolint"
      "helm-ls"
      "incoai/tap/splash"
      "hashangit/omp-t3/omp-t3"
      "jq"
      "markdownlint-cli"
      # mise verifies GitHub attestations and npm provenance through Sigstore's
      # TUF repo, which now refuses TLS 1.2. nixpkgs builds mise with native-tls
      # (Apple Secure Transport, which never offers 1.3), so every verifying
      # install dies on "TUF repository load failed". Upstream forces rustls on
      # Apple in v2026.12.2 (jdx/mise#16410), but 26.05 carries 2026.5.12 and
      # unstable and master are still at 2026.11.6 — no nixpkgs channel works.
      "mise"
      "pre-commit"
      "ripgrep"
      "rtk"
      "shellcheck"
      "starship"
      "terraform-docs"
      "velero"
      "watch"
      "yaml-language-server"
      "yamllint"
      "yq"
      "zsh"
    ];
    casks = [
      # The cask tracks Anthropic's latest release; nixpkgs' claude-code lags.
      "claude-code@latest"
      "firefox"
      "ghostty"
      "google-chrome"
      "orbstack"
      "terraform-linters/tap/tflint"
      "vorssaint"
      # Zed is macOS-only as a cask; the zed formula no longer exists, so a
      # brews entry fails the whole activation's `brew bundle`.
      "zed"
    ];
  };
}
