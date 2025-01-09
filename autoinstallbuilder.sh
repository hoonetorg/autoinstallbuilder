#!/bin/bash

set -e

# Define directories for the ISO structure
BASE_DIR="/autoinstallbuilder"
INPUT_DIR="$BASE_DIR/input"
CIDATA_DIR="$INPUT_DIR/cidata"

OUTPUT_DIR="$BASE_DIR/output"
OUTPUT_ISO="$OUTPUT_DIR/seed.iso"

cd $CIDATA_DIR
cloud-localds $OUTPUT_ISO user-data meta-data
