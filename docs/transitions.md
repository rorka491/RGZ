# Таблица переходов заказа (вариант 34: Интернет-аптека)

Коды действий: create, route, verify_prescription, cancel, mark_paid, expire,
pack, assign_courier, start_delivery, deliver, confirm_delivery, refund.

| Текущее состояние | Действие | Роль | Условие | Новое состояние |
|---|---|---|---|---|
| - | create | buyer | - | created |
| created | route | system | requires_prescription = true | on_review |
| created | route | system | requires_prescription = false | awaiting_payment |
| created | cancel | buyer | - | cancelled |
| on_review | verify_prescription (verified=true) | pharmacist | prescription_verified = true | awaiting_payment |
| on_review | verify_prescription (verified=false) | pharmacist | prescription_verified = false | cancelled |
| on_review | cancel | buyer | - | created |
| awaiting_payment | mark_paid | system | - | paid |
| awaiting_payment | expire | system | срок оплаты истёк (2 часа) | cancelled |
| awaiting_payment | cancel | buyer | - | cancelled |
| paid | pack | warehouse | - | paid (packed = true) |
| paid | assign_courier | system | - | paid (courier_assigned = true) |
| paid | start_delivery | system | packed = true AND courier_assigned = true | in_delivery |
| in_delivery | deliver | courier | - | delivered |
| delivered | confirm_delivery | buyer | - | completed |
| delivered | refund | buyer | - | refunded |

## Состояния

| Код | Название | Описание |
|---|---|---|
| created | Создан | Заказ оформлен, ожидает маршрутизации |
| on_review | На проверке рецепта | Заказ с рецептами ждёт проверки фармацевтом |
| awaiting_payment | Ожидает оплаты | Заказ готов к оплате, действует срок 2 часа |
| paid | Оплачен | Оплата получена, заказ собирается |
| in_delivery | В доставке | Заказ собран и передан курьеру |
| delivered | Доставлен | Курьер передал заказ покупателю |
| completed | Завершён | Покупатель подтвердил доставку (терминальное) |
| cancelled | Отменён | Заказ отменён (терминальное) |
| refunded | Возврат | Деньги возвращены покупателю (терминальное) |
