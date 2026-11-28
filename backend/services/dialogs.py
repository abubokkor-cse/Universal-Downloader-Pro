"""Native OS file/folder picker dialogs (macOS, Windows, Linux)."""
import subprocess
import sys

DIALOG_TIMEOUT = 60  # seconds


def _tk_dialog(directory, prompt):
    try:
        import tkinter as tk
        from tkinter import filedialog
        root = tk.Tk()
        root.withdraw()
        root.attributes('-topmost', True)
        if directory:
            path = filedialog.askdirectory(title=prompt)
        else:
            path = filedialog.askopenfilename(title=prompt)
        root.destroy()
        return path or ''
    except Exception:
        return ''


def _choose(directory, prompt):
    if sys.platform == 'darwin':
        kind = 'folder' if directory else 'file'
        try:
            result = subprocess.run(
                ['osascript', '-e', f'POSIX path of (choose {kind} with prompt "{prompt}")'],
                capture_output=True, text=True, timeout=DIALOG_TIMEOUT,
            )
            if result.returncode != 0:
                return ''
            path = result.stdout.strip()
            return path.rstrip('/') if directory else path
        except Exception:
            return ''

    if sys.platform == 'win32':
        if directory:
            ps_cmd = (
                '[System.Reflection.Assembly]::LoadWithPartialName("System.windows.forms") | Out-Null; '
                '$f = New-Object System.Windows.Forms.FolderBrowserDialog; '
                f'$f.Description = "{prompt}"; '
                'if($f.ShowDialog() -eq [System.Windows.Forms.DialogResult]::OK){ Write-Output $f.SelectedPath }'
            )
        else:
            ps_cmd = (
                '[System.Reflection.Assembly]::LoadWithPartialName("System.windows.forms") | Out-Null; '
                f'$f = New-Object System.Windows.Forms.OpenFileDialog; $f.Title = "{prompt}"; '
                'if($f.ShowDialog() -eq [System.Windows.Forms.DialogResult]::OK){ Write-Output $f.FileName }'
            )
        try:
            res = subprocess.run(['powershell', '-NoProfile', '-Command', ps_cmd],
                                 capture_output=True, text=True, timeout=DIALOG_TIMEOUT)
            return res.stdout.strip() if res.returncode == 0 else ''
        except Exception:
            pass

    # Linux / generic: zenity, then Tkinter
    try:
        cmd = ['zenity', '--file-selection'] + (['--directory'] if directory else []) + [f'--title={prompt}']
        res = subprocess.run(cmd, capture_output=True, text=True, timeout=DIALOG_TIMEOUT)
        if res.returncode == 0 and res.stdout.strip():
            return res.stdout.strip()
    except Exception:
        pass
    return _tk_dialog(directory, prompt)


def choose_folder(prompt='Select Output Folder'):
    return _choose(directory=True, prompt=prompt)


def choose_file(prompt='Select File'):
    return _choose(directory=False, prompt=prompt)
