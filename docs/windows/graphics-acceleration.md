# Graphics acceleration is not Windows-only

Do not treat graphics acceleration as a Windows checkbox. There are four different mechanisms, and only one is real GPU passthrough.

| Mechanism | What it is | Guest scope | What it does not do |
|---|---|---|---|
| KVM | Hardware CPU virtualization using VT-x/AMD-V | Any supported guest | It does not accelerate graphics directly. |
| VirtIO | Paravirtualized I/O devices | Any guest with drivers | It does not provide a GPU by itself. |
| QXL / SPICE | Paravirtualized 2D graphics and remote console | Windows, Linux, and other guests with drivers | No general DirectX/CUDA acceleration. |
| virtio-gpu / virgl | Paravirtualized GPU with optional host 3D rendering | Mainly Linux guests with matching drivers | Not a generic Windows GPU. |
| VFIO passthrough | Assigns a physical GPU through IOMMU | OS-agnostic if guest drivers exist | Host loses that GPU; requires isolated IOMMU group. |

## Verified on the test host

```text
/dev/kvm present
AMD SVM exposed by /proc/cpuinfo
qemu command line: VGA,id=vga,bus=pcie.0,addr=0x1
no vfio or hostpci device
```

KVM is active. There is no GPU passthrough. The guest uses default VGA. Installing VirtIO guest tools also added Red Hat Display drivers, which are for paravirtualized display, not a physical GPU.

## Decision rule

1. Need a normal desktop console? Use SPICE/QXL. Applies to any guest with the driver.
2. Need Linux 3D acceleration? Consider virtio-gpu with virglrenderer and guest support.
3. Need Windows DirectX/GPU compute? Use VFIO GPU passthrough with IOMMU and an isolated group.
4. Need faster CPU/I/O? Use KVM, `cpu: host`, and VirtIO devices. That is not “graphics acceleration”.

## Source trail

- KVM and VirtIO: [QEMU introduction](https://qemu.readthedocs.io/en/master/system/introduction.html)
- QXL/SPICE: [SPICE user manual](https://spice.pages.freedesktop.org/spice-space/spice-user-manual.html)
- virtio-gpu: [QEMU virtio-gpu](https://qemu.readthedocs.io/en/v11.1.2/system/devices/virtio/virtio-gpu.html)
- VFIO: [Linux VFIO documentation](https://docs.kernel.org/driver-api/vfio.html)
- Proxmox passthrough: [Proxmox PCI passthrough](https://github.com/proxmox/pve-docs/blob/master/qm-pci-passthrough.adoc)
