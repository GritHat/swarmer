Use `swarmer ecc status` to see whether ECC is absent, installed at the pin, partial, at another version or ambiguous,
and the conflicts with swarmer's guarantees. `ecc install --plan` prints what ECC's official installer would execute
and change, item by item, before the user's yes. `ecc update --check` shows a new upstream pin with its diff.

swarmer-ecc 1.0: the bridge advises and decides nothing; installing ECC is the user's own commands (swarmer never
launches ECC's installer); verified on Linux only. First use, each command through `swarmer ecc`: `sync --from DIR
--commit C`, `pin --move C --yes`, `ledger --from DIR`, then `check` and `route ITEM`; a command that stops names the
missing step and the command that provides it. What 1.0 holds, what arrives later (owner records and opt-ins,
certificates, the brief assembler and the learned checks in the 5.5 step, the provider layer, a guided install)
and how the extension is installed: ECC.md.
