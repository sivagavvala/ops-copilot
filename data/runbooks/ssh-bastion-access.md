# SSH Bastion Host Access

## When to use
User needs to SSH into internal servers through the bastion (jump host).

## Prerequisites
- VPN must be connected first (see: VPN Token Reset runbook).
- Your SSH public key must be registered in the LDAP directory.

## Steps
1. Ensure VPN is active: `ping bastion.internal` should respond.
2. Connect to the bastion:
   ```
   ssh -J bastion.internal your-username@target-server.internal
   ```
   The `-J` flag uses the bastion as a jump host — you don't need to SSH into the bastion first.
3. If prompted for a password, your SSH key isn't set up. Add your public key:
   - Go to https://selfservice.internal/ssh-keys
   - Paste your `~/.ssh/id_ed25519.pub` contents
   - Wait 5 minutes for LDAP sync

## Common issues
- "Connection refused": The bastion is likely restarting. Check #infra-status on Slack.
- "Permission denied (publickey)": Your key isn't in LDAP, or you're using the wrong username.
- Slow connection: The bastion is shared; peak hours (9-11am) can be slow. Use `bastion-2.internal` as an alternative.

## Escalation
If the bastion host is unreachable for more than 15 minutes, page the Infrastructure on-call via PagerDuty.
