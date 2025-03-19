import os
import sys
import argparse
import subprocess
import shutil

def subprocess_run_wrapper(command, dry_run=None, **kwargs):
    """
    Wrapper for subprocess.run to support dry-run mode.

    Parameters:
    - command (list): The command to be executed as a list of strings.
    - dry_run (bool): If True, the command is only printed and not executed.
    - kwargs: Additional keyword arguments passed to subprocess.run.

    Returns:
    - subprocess.CompletedProcess: The result of subprocess.run (or None in dry-run mode).
    """
    if dry_run is None:  # Default to the global value if not explicitly set
        dry_run = defaultconfig.get('dry_run', False)

    command_str = " ".join(command)  # Convert the command list to a readable string
    if dry_run:
        print(f"[DRY-RUN] Command: {command_str}")
        return None  # Return None in dry-run mode
    else:
        print(f"[EXECUTING] Command: {command_str}")
        return subprocess.run(command, **kwargs)

def yes_no_to_bool(value):
    if value.lower() in {'yes', 'true', 'y'}:
        return True
    elif value.lower() in {'no', 'false', 'n'}:
        return False
    else:
        raise argparse.ArgumentTypeError("Boolean value expected (yes/no).")

def bool_to_yes_no(value: bool):
    if value:
        return "yes"
    else:
        return "no"

def parse_arguments():
    parser = argparse.ArgumentParser(
                description=f"Create a Ubuntu autoinstall image."
            )
    parser.add_argument(
            "--output",
            type=str,
            required=True,
            help="Path to the ouput image file."
            )
    parser.add_argument(
            "--cidata",
            type=str,
            required=True,
            help="Path to the input cidata folder"
            )
    parser.add_argument(
            "--split",
            type=yes_no_to_bool,
            required=True,
            help="Split the image into cidata and installdata partition? (yes/no)."
            )
    parser.add_argument(
            "--installdata",
            type=str,
            required=False,
            help="Path to the input installdata folder"
            )

    return parser

def split_path_file(path_file):
    # Base directory
    dir_base = os.path.dirname(path_file)
    # Full filename
    filename = os.path.basename(path_file)
    # Filename base and extension
    filename_base, filename_ext = os.path.splitext(filename)

    return dir_base, filename, filename_base, filename_ext

def find_files(base_path, output_file=None):
    """
    Mimics the `find` command by listing all files and directories under the given base path.

    Args:
        base_path (str): The directory to search.
        output_file (str, optional): Path to the file where the results will be written.
                                     If None, results are returned as a list.

    Returns:
        list: A list of all found files and directories (if output_file is None).
    """
    results = []
    for root, dirs, files in os.walk(base_path):
        # Include the directories
        for dir_name in dirs:
            relative_path = os.path.relpath(os.path.join(root, dir_name), base_path)
            results.append(f"./{relative_path}")

        # Include the files
        for file_name in files:
            relative_path = os.path.relpath(os.path.join(root, file_name), base_path)
            results.append(f"./{relative_path}")

    # Write results to a file if output_file is specified
    if output_file:
        # Ensure the output directory exists
        os.makedirs(os.path.dirname(output_file), exist_ok=True)
        with open(output_file, "w") as f:
            for item in results:
                f.write(f"{item}\n")
    else:
        return results

def get_folder_size(folder: str) -> int:
    """Returns the total size (in bytes) of all contents in a folder, including subdirectories."""
    total_size = 0
    for dirpath, _, filenames in os.walk(folder):
        for f in filenames:
            file_path = os.path.join(dirpath, f)
            if os.path.isfile(file_path):
                total_size += os.path.getsize(file_path)
    return total_size

def main():
    global defaultconfig
    defaultconfig = {}
    defaultconfig['dry_run'] = False

    script_name_full = os.path.basename(__file__)
    curdir, script_name, script_name_base, script_name_ext = split_path_file(os.path.basename(__file__))

    parser = parse_arguments()
    #parser.print_help()
    args = parser.parse_args()

    output = args.output
    cidata = args.cidata
    split = args.split

    # installdata
    installdata = args.installdata

    cidata_size_gb = 1
    installdata_size_gb = 0

    output_dirname, output_filename, output_basename, output_filename_ext = split_path_file(output)

    if not os.path.exists(output_dirname) or not os.path.isdir(output_dirname):
        print(f"\n[ERROR] output_dirname folder {output_dirname} does not exist or is not a folder - Exiting")
        sys.exit(1)

    if not os.path.exists(cidata) or not os.path.isdir(cidata):
        print(f"\n[ERROR] cidata folder {cidata} does not exist or is not a folder - Exiting")
        sys.exit(1)

    if split:
        if not installdata:
            print(f"[ERROR] if split = yes then installdata is required - Exiting")
            sys.exit(1)
        if not os.path.exists(installdata) or not os.path.isdir(installdata):
            print(f"\n[ERROR] installdata folder {installdata} does not exist or is not a folder - Exiting")
            sys.exit(1)
        installdata_size_gb = ((get_folder_size(installdata) * 12) // 10737418240) + 1

    print(f"Processing cidata: {cidata}")

    fat_path = "/fat"
    btrfs_path = "/btrfs"

    # Ensure necessary directories exist
    for path in { cidata, installdata, fat_path, btrfs_path }:
        os.makedirs(path, exist_ok=True)

    image_size_gb = cidata_size_gb + installdata_size_gb
    fat_label = "cidata"
    btrfs_label = "installdata"

    print("Creating disk image...")
    subprocess_run_wrapper(["qemu-img", "create", "-f", "raw", "-o", "preallocation=off", output, f"{image_size_gb}G"], check=True)

    print("Partitioning the disk...")
    if not split:
        subprocess_run_wrapper([
            "parted", "--script", output, "mklabel", "gpt",
            "mkpart", "primary", "fat32", "1MiB", "100%"
        ], check=True)
    else:
        subprocess_run_wrapper([
            "parted", "--script", output, "mklabel", "gpt",
            "mkpart", "primary", "fat32", "1MiB", "1024MiB",
            "mkpart", "primary", "btrfs", "1024MiB", "100%"
        ], check=True)


    print("Mapping partitions...")
    loop_device = subprocess.check_output(["losetup", "--show", "-fP", output]).decode().strip()
    subprocess_run_wrapper(["kpartx", "-av", loop_device], check=True)

    part1 = f"/dev/mapper/{os.path.basename(loop_device)}p1"
    part2 = f"/dev/mapper/{os.path.basename(loop_device)}p2"

    print("Formatting and mounting partitions")
    subprocess_run_wrapper(["mkfs.vfat", "-F", "32", "-n", fat_label, part1], check=True)
    subprocess_run_wrapper(["mount", part1, fat_path], check=True)
    if split:
        subprocess_run_wrapper(["mkfs.btrfs", "--data", "single", "--metadata", "dup", "-L", btrfs_label, part2], check=True)
        subprocess_run_wrapper(["mount", "-t", "btrfs", "-o", "discard=async",  part2, btrfs_path], check=True)
    
    # rsync
    subprocess_run_wrapper(["rsync", 
        "-rt", "--no-perms", "--no-group", "--no-owner", "--no-acls", "--no-xattrs", "--copy-links", 
        cidata + "/", 
        fat_path + "/"], check=True)
    if split:
        subprocess_run_wrapper(["rsync", 
            "-rt", "--no-perms", "--no-group", "--no-owner", "--no-acls", "--no-xattrs", 
            installdata + "/", 
            btrfs_path + "/"], check=True)

    find_files(fat_path, output_file=f"{output}.filelistfat")
    subprocess_run_wrapper(["umount", fat_path], check=True)
    if split:
        find_files(btrfs_path, output_file=f"{output}.filelistbtrfs")
        subprocess_run_wrapper(["umount", btrfs_path], check=True)

    print("Cleaning up...")
    subprocess_run_wrapper(["kpartx", "-d", loop_device], check=True)
    subprocess_run_wrapper(["losetup", "-d", loop_device], check=True)

    print(f"Disk image {output} created successfully!")

if __name__ == "__main__":
    main()
