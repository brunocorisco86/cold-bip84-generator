"""bip84_vault — Gerador offline de carteiras Bitcoin BIP84.

Política de segurança do pacote (ver AGENTS.md):
* nenhum módulo importa bibliotecas de rede;
* entropia exclusivamente via ``secrets`` / ``os.urandom``;
* segredos (seed, passphrase) nunca são persistidos em disco pelo pacote,
  exceto na ficha Cold exportada explicitamente pelo usuário.
"""

__version__ = "0.3.0"

DERIVATION_PATH = "m/84'/0'/0'"
NETWORK = "mainnet"
