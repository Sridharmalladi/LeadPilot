"""Explicit local credential storage; credentials are never bundled."""
import os
from pathlib import Path
import sys
from dotenv import dotenv_values
from storage import application_dir

DEFAULT_MODEL = 'openai/gpt-4.1-mini'


def development_env():
    return Path(__file__).parent/'.env' if not getattr(sys, 'frozen', False) else application_dir()/'.env'


def load_settings():
    values = {**dotenv_values(development_env()), **dotenv_values(application_dir()/'.env')}
    return os.environ.get('OPENROUTER_API_KEY', values.get('OPENROUTER_API_KEY') or ''), os.environ.get('OPENROUTER_MODEL', values.get('OPENROUTER_MODEL') or DEFAULT_MODEL)


def save_settings(key, model):
    import tempfile
    folder = application_dir(); folder.mkdir(parents=True, exist_ok=True)
    descriptor, temporary = tempfile.mkstemp(dir=folder)
    try:
        with os.fdopen(descriptor, 'w') as stream:
            for name, value in [('OPENROUTER_API_KEY', key), ('OPENROUTER_MODEL', model)]:
                if any(c in value for c in '\r\n\x00'):
                    raise ValueError('Settings cannot contain line breaks.')
                stream.write(name+"='"+value.replace('\\', '\\\\').replace("'", "\\'")+"'\n")
        os.replace(temporary, folder/'.env')
    finally:
        if os.path.exists(temporary): os.unlink(temporary)
