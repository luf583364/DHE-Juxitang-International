"""Create a private local secret once; never overwrite existing configuration."""
from pathlib import Path
import secrets

if __name__ == '__main__':
    var = Path(__file__).resolve().parent.parent / 'var'
    var.mkdir(exist_ok=True)
    key = var / 'secret.key'
    try:
        with key.open('x', encoding='ascii') as file:
            file.write(secrets.token_urlsafe(64))
    except FileExistsError:
        print('Existing configuration preserved.')
    else:
        print('Local configuration created. Secret is not printed.')
