# Scripts

- `setup-project.sh`: installs selected skills into an agent folder. Usage: `setup-project.sh <project> [--agent claude|codex|cursor|copilot|opencode] [--all] [--skills a,b]`. `-h`/`--help` anywhere prints usage to stdout and exits 0 before anything is created; missing arguments, a first argument starting with `-`, or an unknown option exit 2.
- `link-skills.sh`: links selected skill directories; does not overwrite existing non-symlink folders.
- `validate-skills.sh`: checks metadata and basic structure.
- `test-all.sh`: runs validation and shell syntax checks; it does not build a target .NET solution.
