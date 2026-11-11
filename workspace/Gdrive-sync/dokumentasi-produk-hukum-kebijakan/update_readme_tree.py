import re

def update_readme():
    with open('README.md', 'r') as f:
        readme_content = f.read()

    with open('tree_output.txt', 'r') as f:
        tree_content = f.read()

    # The block we want to replace is between ```text and ```
    # after <details>
    pattern = r"(<summary><b>Klik untuk melihat Struktur Lengkap</b></summary>\s*```text\n).*?(\n```\s*</details>)"
    
    new_content = re.sub(pattern, lambda m: f"{m.group(1)}{tree_content}{m.group(2)}", readme_content, flags=re.DOTALL)
    
    with open('README.md', 'w') as f:
        f.write(new_content)

if __name__ == '__main__':
    update_readme()
    print("README.md updated successfully.")
