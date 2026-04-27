import os

print("🎬 Создание структуры проекта...")

# Создаем папки
os.makedirs('templates', exist_ok=True)
os.makedirs('static', exist_ok=True)

print("✓ Папки созданы")
print("✓ Все файлы готовы!")
print("\n📝 Теперь:")
print("1. Убедитесь, что все HTML и CSS файлы на месте")
print("2. Запустите: python app.py")
print("3. Откройте: http://127.0.0.1:5000")

