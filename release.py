#!/usr/bin/env python3
"""
Automates making releases for Godot project.
"""
import os
import re
import subprocess
import sys
from pathlib import Path


def get_editor():
    """Get default editor command."""
    # Check env var first
    env_editor = os.environ.get('EDITOR')
    if env_editor:
        return env_editor
    
    # Fallback to common editors
    for editor in ['vim', 'nano', 'emacs']:
        return editor
    return 'vim'

def update_project_godot(project_path: Path, version: str) -> bool:
    """Update config/version in project.godot"""
    content = project_path.read_text()
    # Match config/version="1.4.1" pattern
    pattern = r'(config/version=")[^"]*(")'
    replacement = r'\g<1>' + version + r'\g<2>'
    new_content = re.sub(pattern, replacement, content)
    
    if new_content == content:
        print(f"Warning: Could not find config/version in {project_path}")
        return False
    
    project_path.write_text(new_content)
    print(f"Updated project.godot version to {version}")
    return True

def bump_android_version_code(presets_path: Path, version: str) -> bool:
    """Bump version/code for all Android presets in export_presets.cfg"""
    content = presets_path.read_text()
    
    # Parse version string to numeric code
    # Convert 1.4.1 -> 10401 or similar
    # For simplicity, use semantic version to code: major*10000 + minor*100 + patch
    try:
        parts = version.split('.')
        major = int(parts[0]) if len(parts) > 0 else 0
        minor = int(parts[1]) if len(parts) > 1 else 0
        patch = int(parts[2]) if len(parts) > 2 else 0
        version_code = major * 10000 + minor * 100 + patch
    except ValueError:
        # Fallback: increment current code
        version_code = None
    
    # Find all Android presets and bump version/code
    # Pattern: [preset.X] followed by platform="Android" then version/code=...
    preset_pattern = r'(\[preset\.(\d+)\].*?platform="Android".*?version/code=)(\d+)'
    
    def replace_version_code(match: re.Match[str]) -> str:
        prefix = match.group(1)
        old_code = int(match.group(3))
        
        if version_code is not None:
            new_code = version_code
        else:
            new_code = old_code + 1
        
        # Ensure new code is greater than old
        if new_code <= old_code:
            new_code = old_code + 1
            
        return f"{prefix}{new_code}"
    
    new_content = re.sub(preset_pattern, replace_version_code, content, flags=re.DOTALL)
    
    if new_content == content:
        print(f"Warning: Could not find Android presets with version/code in {presets_path}")
        return False
    
    presets_path.write_text(new_content)
    print("Bumped Android versionCode in export_presets.cfg")
    return True

def update_release_md(release_path: Path, version: str) -> bool:
    """Update first line of RELEASE.md to have correct version"""
    content = release_path.read_text()
    lines = content.splitlines(keepends=True)
    
    if not lines:
        print("Error: RELEASE.md is empty")
        return False
    
    # First line pattern: "Tango.gd | v1.4.1" or similar
    first_line = lines[0]
    # Replace version part
    pattern = r'^(.*\| )v?(\d+\.\d+\.\d+.*)$'
    match = re.match(pattern, first_line.strip())
    
    if match:
        new_first_line = f"{match.group(1)}v{version}\n"
    else:
        # Fallback: just prepend v and replace
        new_first_line = f"Tango.gd | v{version}\n"
    
    lines[0] = new_first_line
    release_path.write_text(''.join(lines))
    print(f"Updated RELEASE.md first line to v{version}")
    return True

def open_editor(filepath: Path) -> bool:
    """Open file in editor"""
    editor = get_editor()
    try:
        subprocess.run([editor, str(filepath)], check=True)
        print(f"Opened {filepath} in {editor}")
        return True
    except subprocess.CalledProcessError as e:
        print(f"Error opening editor: {e}")
        return False

def commit_changes(version: str) -> bool:
    """Commit changes"""
    try:
        subprocess.run(['git', 'add', 'project.godot', 'export_presets.cfg', 'RELEASE.md'], check=True)
        subprocess.run(['git', 'commit', '-m', f'Release v{version}'], check=True)
        print(f"Committed changes as 'Release v{version}'")
        return True
    except subprocess.CalledProcessError as e:
        print(f"Error committing changes: {e}")
        return False

def create_tag(version: str, release_path: Path) -> bool:
    """Create annotated tag"""
    tag_name = f"v{version}"
    try:
        subprocess.run([
            'git', 'tag', '--annotate', '--cleanup=whitespace',
            '--file', str(release_path), tag_name
        ], check=True)
        print(f"Created tag {tag_name}")
        return True
    except subprocess.CalledProcessError as e:
        print(f"Error creating tag: {e}")
        return False

def push_tag() -> bool:
    """Push tag"""
    try:
        subprocess.run(['git', 'push', '--tags'], check=True)
        print("Pushed tag")
        return True
    except subprocess.CalledProcessError as e:
        print(f"Error pushing tag: {e}")
        return False

def confirm(prompt: str) -> bool:
    """Ask user for confirmation"""
    response = input(f"{prompt} [y/N]: ").strip().lower()
    return response in ('y', 'yes')

def main():
    if len(sys.argv) != 2:
        print("Usage: python release.py <version>")
        print("Example: python release.py 1.5.0")
        sys.exit(1)
    
    version = sys.argv[1]
    
    # Validate version format
    if not re.match(r'^\d+\.\d+\.\d+$', version):
        print("Error: Version must be in semantic format X.Y.Z")
        sys.exit(1)
    
    repo_root = Path.cwd()
    project_path = repo_root / 'project.godot'
    presets_path = repo_root / 'export_presets.cfg'
    release_path = repo_root / 'RELEASE.md'
    
    print(f"Starting release process for v{version}")
    print("=" * 50)
    
    # Update project.godot
    if not update_project_godot(project_path, version):
        sys.exit(1)
    
    # Bump Android versionCode
    if not bump_android_version_code(presets_path, version):
        sys.exit(1)
    
    # Update RELEASE.md first line
    if not update_release_md(release_path, version):
        sys.exit(1)
    
    # Open RELEASE.md for user editing
    print("\nOpening RELEASE.md for you to update...")
    open_editor(release_path)
    
    # Commit changes
    if not commit_changes(version):
        sys.exit(1)
    
    # Ask if prepared for release
    print("\n" + "=" * 50)
    if not confirm("Are you prepared for release?"):
        print("Release cancelled. Tag not created.")
        print("You can review changes and run again.")
        sys.exit(0)
    
    # Create tag
    if not create_tag(version, release_path):
        sys.exit(1)
    
    # Push tag
    if not push_tag():
        sys.exit(1)
    
    print("\n" + "=" * 50)
    print(f"Release v{version} completed successfully!")

if __name__ == '__main__':
    main()
