"""Create a private local configuration once, without printing its secret."""
import os
from pathlib import Path
from secrets import token_hex


def main():
    path = Path(__file__).resolve().parent / '.env'
    try:
        # Exclusive creation prevents accidentally replacing an existing key.
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(fd, 'w', encoding='utf-8') as config:
            config.write('DJANGO_MODE=assessment\n')
            config.write(f'DJANGO_SECRET_KEY={token_hex(32)}\n')
            config.write('DJANGO_ALLOWED_HOSTS=localhost,127.0.0.1,[::1]\n')
            config.write('DJANGO_HSTS_SECONDS=3600\n')
            config.write('DJANGO_HSTS_INCLUDE_SUBDOMAINS=false\n')
            config.write('DJANGO_HSTS_PRELOAD=false\n')
    except FileExistsError:
        print('.env already exists; it was not changed.')
    else:
        print('Private .env created for local assessment.')


if __name__ == '__main__':
    main()
