"""Проверка матрицы ролей (КП-01.6) по исходникам EDT-проекта.

Читает src/Roles/<Роль>/Rights.rights и печатает матрицу «роль -> объекты с правами»,
затем проверяет два утверждения КП-01.6:
  1) справочник КлючиДоступа доступен только административным ролям и роли
     настройки подключений LLM;
  2) роль чтения индексируемых документов не даёт прав на административные объекты.
"""

import sys
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(r"E:\git\PageIndex1C\ИндексацияСтраницДокументов\src\Roles")
NS = "{http://v8.1c.ru/8.2/roles}"

ADMIN_ROLES = {"ПолныеПрава", "АдминистраторСистемы"}
SECRETS_OBJECT = "Catalog.КлючиДоступа"
CONNECTION_ROLES = {"НастройкаПодключенийLLM"}

# объекты административного контура: их не должно быть в роли чтения документов
ADMIN_OBJECTS = {
    "Catalog.КлючиДоступа",
    "Catalog.ПодключенияLLM",
    "Catalog.МоделиLLM",
    "Catalog.Пользователи",
}

READ_DOC_ROLE = "ЧтениеИндексируемыхДокументов"
READ_DOC_EXPECTED_READ = {
    "Catalog.ИндексируемыеДокументы",
    "Catalog.ПапкиДокументов",
    "InformationRegister.ТекстыСтраницДокументов",
}


def read_role(path: Path) -> dict:
    """Возвращает {объект: {право: bool}} для файла прав роли."""
    tree = ET.parse(path)
    result: dict = {}
    for obj in tree.getroot().findall(f"{NS}object"):
        name = (obj.findtext(f"{NS}name") or "").strip()
        if not name:
            continue
        rights = {}
        for right in obj.findall(f"{NS}right"):
            rname = (right.findtext(f"{NS}name") or "").strip()
            rvalue = (right.findtext(f"{NS}value") or "").strip().lower() == "true"
            rights[rname] = rvalue
        result[name] = rights
    return result


def main() -> int:
    roles = {}
    for role_dir in sorted(ROOT.iterdir()):
        if not role_dir.is_dir():
            continue
        rights_file = role_dir / "Rights.rights"
        if rights_file.exists():
            roles[role_dir.name] = read_role(rights_file)
        else:
            roles[role_dir.name] = {}

    print("## Матрица прав по исходникам ролей\n")
    print("| Роль | Объектов с правами | КлючиДоступа |")
    print("| --- | --- | --- |")
    for role, objects in roles.items():
        allowed = [o for o, r in objects.items() if any(r.values())]
        secrets = objects.get(SECRETS_OBJECT)
        secrets_mark = "—"
        if secrets:
            granted = sorted(k for k, v in secrets.items() if v)
            secrets_mark = ", ".join(granted) if granted else "—"
        print(f"| `{role}` | {len(allowed)} | {secrets_mark} |")

    failures = []

    for role, objects in roles.items():
        has_secrets = SECRETS_OBJECT in objects and any(objects[SECRETS_OBJECT].values())
        if has_secrets and role not in ADMIN_ROLES and role not in CONNECTION_ROLES:
            failures.append(f"роль {role} имеет права на {SECRETS_OBJECT}")

    if SECRETS_OBJECT not in roles.get("НастройкаПодключенийLLM", {}):
        failures.append("роль НастройкаПодключенийLLM не имеет прав на " + SECRETS_OBJECT)

    read_doc = roles.get(READ_DOC_ROLE)
    if read_doc is None:
        failures.append(f"роль {READ_DOC_ROLE} не найдена")
    else:
        for obj in READ_DOC_EXPECTED_READ:
            if not read_doc.get(obj, {}).get("Read"):
                failures.append(f"роль {READ_DOC_ROLE} не читает {obj}")
        for obj in ADMIN_OBJECTS:
            if read_doc.get(obj) and any(read_doc[obj].values()):
                failures.append(f"роль {READ_DOC_ROLE} имеет права на административный {obj}")

    print()
    if failures:
        print("Расхождения с КП-01.6:")
        for item in failures:
            print(" - " + item)
        return 1
    print("КП-01.6 (по исходникам ролей): расхождений нет")
    return 0


if __name__ == "__main__":
    sys.exit(main())
