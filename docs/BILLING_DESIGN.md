# Subscriptions, buying a report, and a monthly Deciphier plan: design

Status: design only. Nothing here is built. Prices are not set; every price below is a number you type into the Price list later.

## What exists today

- Trial and paid periods per organisation, set by hand.
- An append-only ledger: charges, fees, payments. A payment can extend the paid time. Money is recorded by hand; no card is charged by the Master.
- A price list per product with each option priced per month, per year or one time, in USD by default. It drives the price hint in the approval dialog and the "Price" line in the approval mail.
- Fourteen functions per organisation, including Deciphier (`decipher`). They are switches. A function has no paid period of its own.

## What you asked for, in plain terms

1. A monthly plan for an organisation.
2. A monthly Deciphier plan, bought alone or on top of the plan.
3. The option to buy a single report.
4. Full control: you decide who joins, who gets a trial, whether a trial is extended, what is charged, which licences are in use.

## The gap

| Need | Today | Missing |
|---|---|---|
| Monthly charge | a price and period on the organisation, recorded by hand | the Master raising the charge each month on its own and showing it as due |
| Deciphier monthly | the switch is on or off | a paid-until date for the function, so it switches off by itself when unpaid |
| Buy a report | none | a report product, a way to pay, and a way to deliver the file |
| Paying by card | none | a payment provider |

## Recommended order

**Step 1: charges raised automatically, payment still recorded by you.** No payment provider, no card data, no legal burden yet.
- Each organisation gets a billing cycle: next charge date, price, period.
- A daily job on the Master adds a ledger charge when the date arrives and moves the next date forward. The organisation page shows "balance" and "next charge", which exist already.
- A payment you record clears the balance and extends the paid time. Unpaid for N days (your setting, default 7) the licence locks, as it does today at the end of a paid period.
- The customer gets an e-mail with the amount and your pay note when a charge is raised, and a reminder two days before it locks.

**Step 2: a paid period per function.** Deciphier first, then any function with a price.
- A table `function_subscriptions(org_id, option_key, paid_until)`.
- The licence check returns a function as on only while its `paid_until` is in the future (or while the option has no price). A trial includes every function you tick, as today.
- A payment recorded against an option extends only that option.
- The request form already lets the customer tick options; ticking Deciphier with a monthly price creates its cycle when you approve.

**Step 3: buy a report.**
- A report is a one-time price list entry with a new period `once` (exists) and the type `report`.
- Flow: the customer presses "Buy a report" in the app and sends a request (the same route as access requests, with the option key). You approve in the Master, record the payment, and the app unlocks the download for that one report. Nothing about the chat leaves the device. The report is the numbers file the app already builds.
- Unlock is a one-use token tied to the organisation, spent on first download.

**Step 4: automatic card payments.** Only when volume justifies it.
- Use a hosted payment page from a provider (for example Stripe Checkout or Paddle), so card data never touches the Master.
- The provider sends a signed webhook; the Master verifies the signature and records the payment in the ledger exactly as you would by hand.
- If you choose Paddle, they handle sales tax. With Stripe you handle it yourself or add Stripe Tax. Decide before building.

## Control you keep at every step

- Approval before install stays. No organisation gets a code without your press.
- Trial length per organisation, and every extension, are ledger and audit events with your name on them.
- Every charge, payment, extension and lock is in the events list.
- A "Licences in use" view per organisation: devices, last seen, revoke.

## Questions only you can answer

1. Do you want charges raised monthly in advance, or at the end of the month?
2. How many days after an unpaid charge should the licence lock?
3. Should a locked customer keep read-only access to old numbers, or nothing?
4. Is a report one price for everyone, or priced by the size of the chat?
5. Should Deciphier be sold alone, or only on top of the main plan?
6. Which payment provider, when you reach Step 4?
