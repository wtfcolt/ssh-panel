"""Terminals (Phase 4): embedded sessions and external terminal launching (TD-013, TD-017).

Remote sessions run the user's own ``ssh``, so ``~/.ssh/config``, the agent, passphrase
prompts and ``~/.ssh/known_hosts`` behave exactly as in their normal terminal. ssh-panel
never sees or handles what is typed into a session.
"""
