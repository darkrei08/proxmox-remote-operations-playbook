# Windows guest remote-access ports

This runbook covers the four layers between a controller and a Windows test VM:

1. **Windows service and listener**: `sshd`, WinRM, or TermService must be running and listening on the intended address.
2. **Windows Defender Firewall**: an enabled inbound rule must allow the controller's address and port.
3. **Proxmox firewall**: datacenter, node, VM, and virtual-NIC policy can filter the packet only when the relevant firewall settings and rules are enabled.
4. **L2 bridge and routing**: the VirtIO NIC, Proxmox bridge, VLAN, gateway, and upstream ACLs must carry the packet between the controller and guest.

Proxmox does not open a guest service by itself. The usual first change is inside Windows: start the service, create its listener, and allow only the required controller or management subnet in Windows Defender Firewall. A Proxmox firewall rule is needed only when Proxmox firewall policy is enabled and configured to filter that VM/NIC. See the [Proxmox VE firewall documentation](https://pve.proxmox.com/pve-docs/pve-admin-guide.html#chapter_pve_firewall).

## Layer-by-layer diagnosis

### 1. Windows service and listener

The service must be installed, running, and listening on the guest address. A running process is not enough: verify the TCP listener with `Get-NetTCPConnection`.

### 2. Windows Defender Firewall

The inbound profile must be enabled with an allow rule whose protocol, port, and `RemoteAddress` match the controller. A listener with a blocked inbound rule is still unreachable.

### 3. Proxmox VM and node firewall

Proxmox can filter traffic at datacenter, node, VM, and virtual-NIC scope. The VM/NIC firewall flags and relevant rules must be enabled for that layer to filter. Proxmox does not install `sshd`, configure WinRM, enable RDP, or change Windows Defender Firewall.

### 4. L2 bridge and routing

The guest VirtIO NIC must be attached to a bridge that carries the controller's VLAN or LAN, and upstream routing and ACLs must permit the flow in both directions. A bridge does not create a service or bypass a Windows firewall. If the guest listener and Windows rule are correct but the controller still cannot connect, inspect this path and any Proxmox firewall policy before widening the guest rule.

## Redacted lab evidence

Recorded on 2026-12-01, without publishing private addresses or hostnames:

- The Windows 11 Pro test VM was running and its QEMU Guest Agent was enabled.
- QEMU Guest Agent reported a Windows IPv4 address on the guest Ethernet adapter.
- The controller completed a TCP handshake on `3389`; `22`, `5985`, and `5986` were closed or filtered.
- Windows Defender Firewall profiles were enabled with default inbound action `Block`.
- TermService was running. WinRM was stopped. Existing listeners included `3389` and `445`, but not `22`, `5985`, or `5986`.
- Proxmox inspection showed a VirtIO NIC on the bridge and no enabled VM NIC firewall flag or configured node/VM firewall rules in that snapshot.

A closed or filtered port is not proof of one specific cause. Check the Windows listener, Windows firewall, Proxmox firewall, and bridge/routing layers in that order.

## Inspect without network access

The read-only QEMU Guest Agent path is the current escape hatch while guest network ports are unavailable. It requires the guest agent to be installed and running, but it does not replace SSH, WinRM, or RDP network access.

The `--` separator is required on this Proxmox version. It ends `qm` options; everything after it is passed to the guest command. The syntax is documented in the [`qm` manual](https://pve.proxmox.com/pve-docs/qm.1.html).

```bash
ssh root@<proxmox-host> \
  'qm guest cmd <vmid> network-get-interfaces'

ssh root@<proxmox-host> \
  'qm guest exec <vmid> -- powershell.exe -NoProfile -Command "Get-Service WinRM,TermService,sshd"'

ssh root@<proxmox-host> \
  'qm guest exec <vmid> -- powershell.exe -NoProfile -Command "Get-NetTCPConnection -State Listen"'
```

These are inspection commands. Do not treat successful guest-agent execution as proof that a network port is reachable.

## OpenSSH Server on TCP 22

Run the following in an elevated PowerShell session inside the guest. Replace the scope placeholder with the controller address or a narrowly defined management CIDR. Do not use `Any` unless a separately approved policy requires it.

Microsoft's [OpenSSH installation guide](https://learn.microsoft.com/en-us/windows-server/administration/openssh/openssh_install_firstuse) says that installation normally creates `OpenSSH-Server-In-TCP`; the commands below also verify or create it and then narrow its source scope.

```powershell
# Elevated PowerShell. Use a controller IP or management CIDR, not Any.
$remoteScope = '<controller-ip-or-cidr>'
$capability = Get-WindowsCapability -Online |
    Where-Object Name -like 'OpenSSH.Server*'
if ($capability.State -ne 'Installed') {
    Add-WindowsCapability -Online -Name $capability.Name
}

Start-Service sshd
Set-Service -Name sshd -StartupType Automatic

$ruleName = 'OpenSSH-Server-In-TCP'
if (-not (Get-NetFirewallRule -Name $ruleName -ErrorAction SilentlyContinue)) {
    New-NetFirewallRule -Name $ruleName `
        -DisplayName 'OpenSSH Server (sshd)' `
        -Enabled True -Direction Inbound -Protocol TCP -LocalPort 22 `
        -Action Allow -RemoteAddress $remoteScope
} else {
    Set-NetFirewallRule -Name $ruleName `
        -Enabled True -Action Allow -RemoteAddress $remoteScope
}

Get-Service sshd
Get-NetTCPConnection -LocalPort 22 -State Listen
Get-NetFirewallRule -Name $ruleName |
    Format-List Name,Enabled,Profile,Direction,Action,DisplayName
Get-NetFirewallRule -Name $ruleName |
    Get-NetFirewallPortFilter
```

The service and firewall rule do not authenticate a user. Configure `sshd_config` and install a public key in the correct `authorized_keys` location. For an administrator, Windows OpenSSH uses `%ProgramData%\ssh\administrators_authorized_keys`; for another user it normally uses that user's `.ssh\authorized_keys`. Protect the administrator file so only `SYSTEM` and `Administrators` can read it. See Microsoft's [OpenSSH server configuration](https://learn.microsoft.com/en-us/windows-server/administration/openssh/openssh_server_configuration). Keep private keys outside the repository and never paste one into the guest command line.

Rollback without uninstalling the capability:

```powershell
Disable-NetFirewallRule -Name 'OpenSSH-Server-In-TCP'
Stop-Service sshd
Set-Service -Name sshd -StartupType Manual
```

Remove the OpenSSH capability only as a separate, deliberate cleanup decision. Disabling the rule and stopping the service is the safer boundary when another operator may still need the package.

## WinRM and PowerShell remoting on TCP 5985/5986

`Enable-PSRemoting` starts/configures WinRM and normally prepares HTTP remoting on TCP `5985`. It does **not** create a secure HTTPS listener on `5986`; HTTPS requires a suitable server certificate, an HTTPS WinRM listener, and a matching narrowly scoped firewall rule. Do not open `5986` before those three pieces exist.

First identify the guest network profile. On Domain or Private, use the normal command. On a Public profile, Microsoft's [`Enable-PSRemoting` documentation](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/enable-psremoting) documents `-SkipNetworkProfileCheck`; it keeps the generated Public-profile rule limited to the local subnet. Do not replace that restriction with `-RemoteAddress Any`.

```powershell
# Elevated PowerShell. Confirm the profile and source scope first.
$remoteScope = '<controller-ip-or-cidr>'
Get-NetConnectionProfile | Select-Object Name,InterfaceAlias,NetworkCategory

# Domain or Private profile:
Enable-PSRemoting -Force

# Public profile only, after confirming that the controller is in the intended subnet:
# Enable-PSRemoting -SkipNetworkProfileCheck -Force

# Inspect the actual rule names on this Windows build, then narrow them.
$winrmRules = Get-NetFirewallRule -Name 'WINRM-*' -ErrorAction SilentlyContinue
$winrmRules | Format-Table Name,Enabled,Profile,Direction,Action
$winrmRules | Set-NetFirewallRule -Enabled True -RemoteAddress $remoteScope

Get-Service WinRM
winrm enumerate winrm/config/listener
Get-NetTCPConnection -LocalPort 5985,5986 -State Listen
```

A 5985 listener is HTTP and must be restricted to a trusted management path. A 5986 listener is not ready until certificate-based HTTPS configuration has been completed and verified; do not create a blanket firewall exception as a substitute. Authentication still depends on the WinRM authentication policy and an account permitted to use remoting. Test with the intended credentials from the controller rather than treating an open TCP port as successful authentication.

Rollback when WinRM is not needed:

```powershell
Disable-PSRemoting -Force
Get-NetFirewallRule -Name 'WINRM-*' -ErrorAction SilentlyContinue |
    Disable-NetFirewallRule
```

Stopping or disabling WinRM can break other management tooling. If another approved workflow uses it, disable only the specific scoped rule or listener that this change introduced.

## RDP on TCP 3389

Windows 11 Pro can accept incoming RDP. Keep Network Level Authentication (NLA) enabled, allow only the approved controller scope, and authorize only the required users. Microsoft recommends NLA because authentication occurs before a remote session is created; see [Enable Remote Desktop on your PC](https://learn.microsoft.com/en-us/windows-server/remote/remote-desktop-services/remotepc/remote-desktop-allow-access).

Use these commands from an elevated PowerShell session only after confirming the change is intended. They enable the prerequisite, keep NLA enabled, and scope the built-in Remote Desktop rules.

```powershell
$remoteScope = '<controller-ip-or-cidr>'
$terminalServer = 'HKLM:\SYSTEM\CurrentControlSet\Control\Terminal Server'
$rdpTcp = "$terminalServer\WinStations\RDP-Tcp"

# Windows 11 Pro/Enterprise/Education/Server is required for inbound RDP.
Get-ComputerInfo -Property WindowsProductName
Set-ItemProperty -Path $terminalServer -Name fDenyTSConnections -Type DWord -Value 0
Set-ItemProperty -Path $rdpTcp -Name UserAuthentication -Type DWord -Value 1

Get-NetFirewallRule -DisplayGroup 'Remote Desktop' |
    Set-NetFirewallRule -Enabled True -RemoteAddress $remoteScope

Get-Service TermService
Get-ItemProperty -Path $terminalServer -Name fDenyTSConnections
Get-ItemProperty -Path $rdpTcp -Name UserAuthentication
Get-NetFirewallRule -DisplayGroup 'Remote Desktop' |
    Format-Table Name,Enabled,Profile,Direction,Action
Get-NetTCPConnection -LocalPort 3389 -State Listen
Get-LocalGroupMember -Group 'Remote Desktop Users'
```

`fDenyTSConnections = 0`, a running TermService, a 3389 listener, and an allowed firewall rule are prerequisites, not proof that login will succeed. The user must be an administrator or a member of `Remote Desktop Users`, and NLA-compatible credentials are required. Do not set `UserAuthentication` to `0` to work around a client problem.

Rollback the enablement while preserving the service package:

```powershell
Set-ItemProperty -Path 'HKLM:\SYSTEM\CurrentControlSet\Control\Terminal Server' `
    -Name fDenyTSConnections -Type DWord -Value 1
Disable-NetFirewallRule -DisplayGroup 'Remote Desktop'
```

## Verify from both sides

### Inside the guest

Confirm the service, listener, firewall action, and source scope. Run the relevant checks after every change; do not infer one layer from another.

```powershell
Get-Service sshd,WinRM,TermService
Get-NetTCPConnection -LocalPort 22,3389,5985,5986 -State Listen -ErrorAction SilentlyContinue
Get-NetFirewallRule -Name 'OpenSSH-Server-In-TCP','WINRM-*' -ErrorAction SilentlyContinue |
    Format-Table Name,Enabled,Profile,Direction,Action
Get-NetFirewallRule -DisplayGroup 'Remote Desktop' |
    Format-Table Name,Enabled,Profile,Direction,Action
```

### From the Linux controller

Use the current redacted guest address, not a stale value from a previous DHCP lease. A successful TCP handshake proves only that the path and listener accepted the connection; SSH/WinRM/RDP authentication still has to succeed.

```bash
guest='<guest-ip>'
for port in 22 3389 5985 5986; do
  nc -vz -w 3 "$guest" "$port"
done
```

Then use the protocol client with the intended identity:

```bash
ssh -o BatchMode=yes -o ConnectTimeout=5 <windows-user>@<guest-ip> 'whoami'
# WinRM and RDP require their respective client tools and approved credentials.
```

If the guest check shows no listener, fix the service. If it shows a listener but the controller cannot connect, inspect Windows Defender Firewall, Proxmox firewall enablement/rules, then the bridge/VLAN/route and upstream ACL. Do not widen a rule to `Any` to skip that diagnosis.

## Source references

- [Microsoft: Get started with OpenSSH Server for Windows](https://learn.microsoft.com/en-us/windows-server/administration/openssh/openssh_install_firstuse)
- [Microsoft: OpenSSH Server Configuration for Windows](https://learn.microsoft.com/en-us/windows-server/administration/openssh/openssh_server_configuration)
- [Microsoft: Enable-PSRemoting](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/enable-psremoting)
- [Microsoft: Enable Remote Desktop on your PC](https://learn.microsoft.com/en-us/windows-server/remote/remote-desktop-services/remotepc/remote-desktop-allow-access)
- [Proxmox VE Administration Guide: Firewall](https://pve.proxmox.com/pve-docs/pve-admin-guide.html#chapter_pve_firewall)
- [Proxmox `qm` manual: QEMU Guest Agent execution](https://pve.proxmox.com/pve-docs/qm.1.html)
