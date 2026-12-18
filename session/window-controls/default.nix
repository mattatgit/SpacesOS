{ pkgs }:
pkgs.runCommand "spaces-window-controls" { } ''
  ${pkgs.python3}/bin/python3 ${./.}/build.py "$out"
''
