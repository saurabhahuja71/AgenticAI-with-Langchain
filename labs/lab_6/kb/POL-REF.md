# POL-REF Refunds and Approval Limits

## 1. Scope
Applies to every refund, partial refund and goodwill credit issued to a customer, by a person or by an automated agent.

## 2. Refund limits
An agent, human or AI, may issue a refund of up to 200 USD on its own. Refunds above 200 USD and up to 1,000 USD need approval from a Customer Care supervisor before they are issued. Refunds above 1,000 USD must be escalated to the Finance team as a ticket and cannot be issued by Customer Care.

## 3. One refund per order line
An order line can be refunded only once. A second refund for the same order requires a supervisor, even below 200 USD. Every refund must carry an idempotency key so that a retried request never pays twice.

## 4. Refund method
Refunds go back to the original payment method. Store credit may be offered instead, only if the customer agrees.

## 5. Records
Every refund records the order, the amount, the reason and who approved it. Refunds without a reason are rejected by the system.
