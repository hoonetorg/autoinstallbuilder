FROM ubuntu:24.04

# Install dependencies
RUN apt-get update && apt-get install -y \
    cloud-image-utils \
    && rm -rf /var/lib/apt/lists/*

# Create working directory
WORKDIR /autoinstallbuilder

# Create the bootable files directory
RUN mkdir -p /autoinstallbuilder/input /autoinstallbuilder/output 

# Copy the build script into the container
COPY autoinstallbuilder.sh /autoinstallbuilder/

# Set the entrypoint to the build script
ENTRYPOINT ["/bin/bash", "/autoinstallbuilder/autoinstallbuilder.sh"]

