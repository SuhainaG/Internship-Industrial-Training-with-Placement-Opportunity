#!/usr/bin/env python3
"""
Quick fix script to resolve template issues
Run this script to fix the template problems
"""

import os

def create_templates_directory():
    """Create templates directory if it doesn't exist"""
    if not os.path.exists('templates'):
        os.makedirs('templates')
        print("Created templates directory")
    
def remove_base_template_references():
    """Remove any references to base.html template that don't exist"""
    template_files = ['templates/index.html', 'templates/register.html', 'templates/upload.html', 'templates/profile.html']
    
    for template_file in template_files:
        if os.path.exists(template_file):
            with open(template_file, 'r', encoding='utf-8') as f:
                content = f.read()
            
            # Remove any {% extends "base.html" %} lines
            content = content.replace('{% extends "base.html" %}', '')
            content = content.replace("{% extends 'base.html' %}", '')
            
            # Remove any unclosed block tags
            lines = content.split('\n')
            cleaned_lines = []
            skip_until_endblock = False
            
            for line in lines:
                if '{% block' in line and 'endblock' not in line:
                    skip_until_endblock = True
                    continue
                elif '{% endblock %}' in line or '{% endblock' in line:
                    skip_until_endblock = False
                    continue
                elif not skip_until_endblock:
                    cleaned_lines.append(line)
            
            content = '\n'.join(cleaned_lines)
            
            with open(template_file, 'w', encoding='utf-8') as f:
                f.write(content)
            
            print(f"Fixed {template_file}")

def main():
    print("Fixing template issues...")
    create_templates_directory()
    remove_base_template_references()
    print("Template fixes complete!")
    print("\nNow you can run: python app.py")

if __name__ == "__main__":
    main()