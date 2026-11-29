# Step 1 representative restore

The owner checks that the preparation worksheets and evidence can be recovered from the independent backup. The source archive, completed backup snapshot and writable scratch directory are three arguments to this shell function. The scratch directory must be outside the archive and snapshot, with space for the preparation subtree. Both worksheets must be present. Keep each restored copy for review until the owner has checked the result.

```sh
step1_restore_prep() (
  set -eu
  archive_root=$(cd "$1" && pwd -P) || exit 1
  snapshot_root=$(cd "$2" && pwd -P) || exit 1
  scratch_root=$(cd "$3" && pwd -P) || exit 1
  case "$scratch_root/" in
    "$archive_root/"*|"$snapshot_root/"*)
      echo "STOP: choose restore scratch outside the archive and backup snapshot" >&2
      exit 1 ;;
  esac
  original="$archive_root/week0/step1-prep"
  backed_up="$snapshot_root/archive/week0/step1-prep"
  for tree in "$original" "$backed_up"; do
    [ -s "$tree/bom.md" ] && [ -s "$tree/wiring.md" ] || {
      echo "STOP: preparation worksheets missing from source or backup" >&2
      exit 1
    }
    links=$(find "$tree" -type l -print) || exit 1
    [ -z "$links" ] || { echo "STOP: representative restore needs file contents for each link" >&2; exit 1; }
  done
  restored=$(mktemp -d "$scratch_root/kedalion-step1-restore.XXXXXXXX") || exit 1
  cp -Rp "$backed_up" "$restored/step1-prep" || exit 1
  diff -qr "$original" "$restored/step1-prep" || exit 1
  printf 'Verified representative restore of week0/step1-prep into %s\n' "$restored"
)
```

Use a fresh scratch subdirectory for each call. After the backup tool and full source-to-snapshot comparison succeed, run the following before adding the new backup completion log to the source tree.

```sh
step1_restore_prep "$SOURCE_ARCHIVE" "$BACKUP_SNAPSHOT" "$RESTORE_SCRATCH"
```
 Append the restore output and exit status to the completion log. A missing worksheet, an external link, a failed copy or a difference leaves the restore open. Keep the failed log, then repeat into a fresh destination after resolving the cause. This observation covers the preparation snapshot. Row 02 and later records enter subsequent backups.

The walkthrough's two-mounted-volume recipe also asks the owner to confirm distinct physical storage, the SSD's SuperSpeed link and the measured free space. The row 02 parser accepts a named backup target and the dataset directory. It measures available bytes. Backup completion and restore evidence remain separate owner observations.
