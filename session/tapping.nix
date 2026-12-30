{ pkgs }:
# Keep the opt-in profile identical to this build's rc.xml except for tapping.
# The preference can only select between immutable configurations.
pkgs.runCommand "spaces-rc-tapping.xml" {} ''
  substitute ${./rc.xml} "$out" \
    --replace-fail '<tap>no</tap>' '<tap>yes</tap>' \
    --replace-fail '<tapAndDrag>no</tapAndDrag>' '<tapAndDrag>yes</tapAndDrag>'
''
