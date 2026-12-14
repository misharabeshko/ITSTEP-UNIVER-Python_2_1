from abc import ABC, abstractmethod


# Кастомна помилка з вказівкою конкретного проблемного поля
class BatchValidationError(ValueError):
    def __init__(self, field, message):
        self.field = field
        self.message = message
        super().__init__(f"Помилка в полі '{field}': {message}")


# Базовий контракт для всіх типів партій (поліморфізм через ABC)
class DrugBatch(ABC):
    def __init__(self, code, quantity):
        self.code = code
        self.quantity = quantity

    @abstractmethod
    def calculate_handling_cost(self):
        pass


# Звичайна партія
class StandardBatch(DrugBatch):
    def calculate_handling_cost(self):
        return self.quantity * 1.5


# Холодова партія
class ColdChainBatch(DrugBatch):
    def calculate_handling_cost(self):
        return self.quantity * 3.0 + 50.0


# Сирі вхідні дані
class RawBatchInput:
    def __init__(self, batch_type, code, quantity_raw):
        self.batch_type = batch_type
        self.code = code
        self.quantity_raw = quantity_raw


# Нормалізовані вхідні дані
class NormalizedBatchInput:
    def __init__(self, batch_type, code, quantity):
        self.batch_type = batch_type
        self.code = code
        self.quantity = quantity


# Крок 1: нормалізація даних (пробіли, кома -> крапка, приведення типів)
def normalize_input(raw):
    norm_type = raw.batch_type.strip().lower()
    norm_code = raw.code.strip().upper()
    cleaned_qty_str = raw.quantity_raw.strip().replace(",", ".")

    try:
        norm_qty = float(cleaned_qty_str)
    except ValueError:
        raise BatchValidationError("quantity", "кількість має бути числом")

    return NormalizedBatchInput(norm_type, norm_code, norm_qty)


# Крок 2: валідація нормалізованих даних у ядрі
def validate_normalized_input(data):
    if data.code == "":
        raise BatchValidationError("code", "код партії не може бути порожнім")

    if len(data.code) < 3:
        raise BatchValidationError("code", "код партії має містити мінімум 3 символи")

    if data.quantity <= 0:
        raise BatchValidationError("quantity", "кількість має бути більшою за нуль")

    if data.batch_type not in {"standard", "cold"}:
        raise BatchValidationError("batch_type", f"невідомий тип партії '{data.batch_type}'")


# Вихідний порт для збереження партій
class BatchRepositoryPort(ABC):
    @abstractmethod
    def save(self, batch, handling_cost):
        pass


# Адаптер сховища в пам'яті
class InMemoryBatchRepositoryAdapter(BatchRepositoryPort):
    def __init__(self):
        self.saved_records = []

    def save(self, batch, handling_cost):
        self.saved_records.append((batch, handling_cost))


# Сервіс ядра: нормалізує, перевіряє, створює партію, рахує вартість і зберігає
class IntakeService:
    def __init__(self, repo):
        self._repo = repo

    def _create_batch_object(self, data):
        if data.batch_type == "standard":
            return StandardBatch(data.code, data.quantity)
        if data.batch_type == "cold":
            return ColdChainBatch(data.code, data.quantity)
        raise BatchValidationError("batch_type", f"невідомий тип '{data.batch_type}'")

    def process_intake(self, raw):
        normalized = normalize_input(raw)
        validate_normalized_input(normalized)
        batch = self._create_batch_object(normalized)
        handling_cost = batch.calculate_handling_cost()
        self._repo.save(batch, handling_cost)
        return handling_cost


# Composition root: збирає адаптери та сервіс в одному місці
def build_application():
    repo_adapter = InMemoryBatchRepositoryAdapter()
    service = IntakeService(repo_adapter)
    return service, repo_adapter


# Приклад запуску
service, memory_repo = build_application()

raw_ok = RawBatchInput(batch_type=" cold ", code=" b-777 ", quantity_raw=" 12,5 ")
cost = service.process_intake(raw_ok)
print("Вартість обробки:", cost)
print("Записів у пам'яті:", len(memory_repo.saved_records))

try:
    bad = RawBatchInput(batch_type="standard", code="  ", quantity_raw="10")
    service.process_intake(bad)
except BatchValidationError as err:
    print("Помилка в полі:", err.field, "| Причина:", err.message)