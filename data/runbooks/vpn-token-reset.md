# VPN Token Reset

## When to use
User is locked out of VPN or their token has expired.

## Steps
1. Open the IT Self-Service Portal at https://selfservice.internal/vpn
2. Click "Reset VPN Token" under the Security section.
3. Authenticate with your corporate SSO credentials.
4. Select "Generate New Token" — this invalidates the old token immediately.
5. Scan the QR code with your authenticator app (Google Authenticator or Okta Verify).
6. Test the new token by connecting to `vpn.company.internal`.

## Common issues
- If SSO login fails, your AD account may be locked. Contact the helpdesk at ext. 4400.
- QR code not scanning? Use the "Manual Entry" option and type the secret key.
- Token works but VPN still fails? Check that you're using the correct VPN profile (prod vs staging).

## Escalation
If the portal is down or the token reset doesn't work after two attempts, escalate to the Network Security team in #net-sec on Slack.
