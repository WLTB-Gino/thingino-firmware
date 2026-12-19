# 0001-gc3003a-hvflip-rmw.patch

Replaces gc3003a.c blind-write sensor_set_vflip with read-modify-write
sensor_set_hvflip (port of gc3003.c/gc8613.c pattern): regs 0x0015+0x0d15,
bit0=mirror, bit1=flip, modes 0/1/2/3. VFLIP event carries the combined
mode value (hal routes T41 flips as SetHVFLIP -> sensor_mode).

## Apply (b39a flow — patch is NOT auto-applied by the build)

    patch -p1 -d <output>/<cam>-4.4.94-uclibc/build/ingenic-sdk-<sha>/4.4.94 \
        < package/thingino-bulbcam/patches/0001-gc3003a-hvflip-rmw.patch
    rm -f <sdk-build-dir>/.stamp_built .stamp_installed .stamp_target_installed
    make GROUP=exp CAMERA=wyze_bulbcam_t41nq_gc3003a_atbm6062s

Kernel (uImage) is NOT touched: sensor_gc3003a_t41.ko is a rootfs module.
b38a uImage sha de5d9226 must be preserved by the build (gate).
