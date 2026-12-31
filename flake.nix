{
  description = "bloodaudio: general-purpose audio foundation for Blood";

  inputs = {
    nixpkgs.url = "github:NixOS/nixpkgs/nixpkgs-unstable";
    bloodwerk = {
      url = "github:bloodwerk/bloodwerk.nix";
      inputs.nixpkgs.follows = "nixpkgs";
    };
  };

  outputs =
    { self, nixpkgs, bloodwerk }:
    let
      systems = [ "x86_64-linux" ];
      forAllSystems = nixpkgs.lib.genAttrs systems;
      pkgsFor =
        system:
        import nixpkgs {
          inherit system;
          config.allowUnfree = true;
          overlays = [ bloodwerk.overlays.default ];
        };
    in
    {
      packages = forAllSystems (
        system:
        let
          pkgs = pkgsFor system;
        in
        {
          # The bloodaudio CLI, built offline with the packaged compiler.
          # The same build runs `blood check` and `blood test` first.
          default = pkgs.buildBloodPackage {
            pname = "bloodaudio";
            version = "0.1.0";
            src = ./.;
            entry = "bloodaudio.cli.main";
            meta = {
              mainProgram = "bloodaudio";
              description = "General-purpose audio foundation for Blood: WAV I/O, PCM, DSP, analysis";
              license = nixpkgs.lib.licenses.mit;
            };
          };
        }
      );

      devShells = forAllSystems (
        system:
        let
          pkgs = pkgsFor system;
        in
        {
          default = pkgs.mkShellNoCC {
            packages = [
              pkgs.blood
              # Development-only reference tooling (fixture generation,
              # AudioSig comparisons). Never part of the runtime closure.
              pkgs.python3
            ];
          };
        }
      );

      checks = forAllSystems (
        system:
        let
          pkgs = pkgsFor system;
        in
        {
          # The package derivation itself runs `blood check` and
          # `blood test` (native tests) before building the CLI.
          package = self.packages.${system}.default;


          # Release metadata and fixture provenance consistency.
          version-consistency = pkgs.runCommand "bloodaudio-version-consistency" {
            nativeBuildInputs = [ pkgs.python3 ];
          } ''
            python3 ${./.}/reference/check_versions.py
            cd ${./.}
            python3 -m unittest reference.test_check_versions
            python3 reference/generate_fixtures.py --check
            touch $out
          '';

          # CLI contract tests execute the built binary end to end.
          cli-smoke =
            pkgs.runCommand "bloodaudio-cli-smoke"
              {
                nativeBuildInputs = [
                  pkgs.blood
                  pkgs.python3
                  pkgs.bash
                ];
              }
              ''
                export HOME="$TMPDIR/home"
                export XDG_CACHE_HOME="$TMPDIR/cache"
                export XDG_CONFIG_HOME="$TMPDIR/config"
                export XDG_DATA_HOME="$TMPDIR/data"
                export BLOOD_DB="$TMPDIR/blood-db"
                export BLOOD_OFFLINE=1
                mkdir -p "$HOME" "$XDG_CACHE_HOME" "$XDG_CONFIG_HOME" "$XDG_DATA_HOME" "$BLOOD_DB"
                cp -R ${./.} src
                chmod -R u+w src
                find src -type l -delete
                cd src
                bash tests/integration/cli_smoke.sh
                python3 reference/generate_fixtures.py --check
                touch $out
              '';
        }
      );
    };
}
