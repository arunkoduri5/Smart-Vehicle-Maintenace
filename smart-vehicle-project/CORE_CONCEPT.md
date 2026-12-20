# Smart Vehicle Maintenance and Fuel Efficiency System

## 1. Project concept

This system helps a vehicle owner track fuel purchases, measure mileage, record services, see maintenance reminders and understand vehicle expenses. The owner enters readings and refill/service details. The backend stores them and applies transparent rules to produce reports and recommendations.

The project addresses three practical problems: owners forget service dates, cannot easily notice falling mileage, and keep fuel and service costs in separate places.

## 2. Objective and scope

The main objective is to help owners make timely maintenance decisions using their own records. The implemented system supports multiple users and multiple vehicles per user, litre-based fuel logging, full-tank mileage estimation, date/odometer reminders and monthly expense reports.

This version is based on manual entry. It does not read real-time engine sensors, diagnose mechanical faults, predict exact savings, book mechanics or send external messages. “Smart” means deterministic analysis of recorded data.

## 3. System actors

| Actor/component | Responsibility |
|---|---|
| Vehicle owner | Registers, adds vehicles, records fuel/services, manages schedules and reviews reports |
| Web interface | Presents forms and reports through authenticated API requests |
| Application server | Validates input, verifies ownership and coordinates database transactions |
| Calculation module | Computes purchase cost, measurable mileage, trends and monthly expenses |
| Reminder worker | Evaluates pending schedules and creates deduplicated in-app notifications |
| Database | Stores records and enforces relationships and constraints |

There is no administrator role in this backend because the supplied model requires vehicle owners only.

## 4. Functional requirements and implementation

| ID | Requirement | Implemented endpoint/module |
|---|---|---|
| FR-01 | Register, authenticate and log out users | `/api/auth/*` |
| FR-02 | Manage owned vehicles and current odometer | `/api/vehicles` and vehicle routes |
| FR-03 | Store validated fuel purchases and server-computed cost | `/fuel-logs` |
| FR-04 | Calculate mileage using completed full-tank intervals | `/efficiency` |
| FR-05 | Record services and their expenses | `/service-records` |
| FR-06 | Set service deadlines by date, odometer or both | `/maintenance-schedules` |
| FR-07 | Notify the owner of upcoming/due maintenance | `/api/notifications`, reminder worker |
| FR-08 | Complete a schedule when a matching service is recorded | `/service-records` with `schedule_id` |
| FR-09 | Identify significant mileage changes with evidence | `/insights` |
| FR-10 | Report monthly and annual fuel/service spending | `/expenses?year=2026` |
| FR-11 | Prevent access to another owner's records | Ownership checks on every vehicle-related route |

## 5. Fuel calculation algorithm

### Purchase cost

`Total cost = litres purchased × price per litre`

Example: 10.5 litres at ₹100/litre costs ₹1,050.00. Decimal arithmetic calculates and rounds cost to two decimal places. The client cannot supply its own total.

### Full-tank mileage

1. Find a full-tank entry to establish the initial baseline.
2. Add fuel from every following entry, including partial refills.
3. When the next full-tank entry arrives, compute distance from the baseline reading.
4. Divide distance by the total fuel purchased after the baseline, including the final refill.
5. Make that final full-tank entry the next baseline.
6. Exclude an incomplete trailing interval from mileage.

`Mileage = distance travelled / fuel litres in the completed interval`

| Entry | Odometer | Fuel | Full tank? | Role |
|---|---:|---:|---|---|
| A | 1,000 km | 30 litres | Yes | Baseline; its fuel is excluded from interval consumption |
| B | 1,100 km | 5 litres | No | Included in fuel total |
| C | 1,300 km | 15 litres | Yes | Completes the interval |

Mileage = (1,300 − 1,000) / (5 + 15) = **15 km/litre**.

If those two included purchases cost ₹2,000 in total, measured fuel cost/km = ₹2,000 / 300 = **₹6.667/km**. All recorded fuel purchases cost ₹5,000, including the baseline fill. Purchased spending and interval fuel consumption therefore have different scopes.

Overall mileage uses total measured distance divided by total measured fuel; it does not average individual mileage numbers equally. Strictly increasing odometers and positive quantities protect against zero denominators.

## 6. Efficiency trend and recommendations

The latest completed interval is compared with a fuel-weighted baseline of up to three previous completed intervals.

`Change (%) = (latest mileage − baseline mileage) / baseline mileage × 100`

| Condition | Result |
|---|---|
| Fewer than two completed intervals | Insufficient data; request more full-tank readings |
| Change ≤ −15% | Declining; suggest checking records, tyre pressure, driving conditions and maintenance |
| Change ≥ +15% | Improving |
| Other changes | Stable |

Example: baseline mileage is 20 km/litre and latest mileage is 17 km/litre. Change is −15%, so the system flags a decline. This is a transparent project threshold, not a manufacturer standard. It should be calibrated with real usage before a wider deployment.

Recommendations include their rule code, priority and supporting evidence. A decline does not prove an engine problem: tank filling, traffic, load and driving patterns also affect these estimates. The software gives no guaranteed fuel savings or mechanical diagnosis.

## 7. Maintenance decision algorithm

For each pending schedule:

1. Calculate remaining days if a due date exists.
2. Calculate remaining kilometres if an odometer threshold exists.
3. If either remaining value is zero or negative, classify as `due`.
4. Otherwise, if within 7 days or 500 km, classify as `upcoming`.
5. Otherwise classify as `pending`.
6. A completed schedule remains `completed`.

Date and distance use **OR** logic: whichever limit is reached first triggers maintenance. Seven days and 500 km are configurable policy choices for this project version, not recommendations for a particular car model.

The database allows one notification of each kind per schedule. Rechecking does not create duplicates. Editing a pending schedule replaces stale alerts. Recording the matching service completes the schedule, links the service ID and marks its alerts read in one transaction. The next service cycle requires a new schedule.

## 8. Expense reporting

The system groups fuel purchase cost and service cost by the recorded month for a requested year. It returns all 12 months, including zero-spending months, and annual totals.

`Monthly total = recorded fuel purchase cost + recorded service cost`

Partial fills and the baseline fill are included because the report measures spending. The report does not infer litres consumed within a calendar month, depreciation, insurance or unrecorded costs. Currency is consistent per installation, default INR.

## 9. Data relationships

| Relationship | Cardinality |
|---|---|
| User → vehicles | One to many |
| Vehicle → fuel logs | One to many |
| Vehicle → service records | One to many |
| Vehicle → maintenance schedules | One to many |
| User/vehicle → notifications | One to many |
| Maintenance schedule → notifications | One to many; unique upcoming/due kind |
| Completed schedule → recorded service | Optional link |

Vehicle records carry the owner ID. Related routes first verify vehicle ownership. Notifications independently check their user ID. Foreign keys ensure related records exist, and vehicle deletion removes dependent records.

## 10. Quality requirements

| Quality | Implemented measure | Practical limit |
|---|---|---|
| Security | Salted password hashing, expiring/revocable sessions, ownership checks, parameterized queries | Hosted use needs HTTPS and broader abuse protection |
| Integrity | Constraints, integer minor units, atomic writes and versioned migrations | Historical log correction needs a later audit/recalculation feature |
| Reliability | Persistent database and idempotent reminder generation | Worker runs only while the server is running |
| Maintainability | Separate validation, security, persistence and business-rule modules | PostgreSQL migration requires a persistence adapter change |
| Usability | Generated interactive API documentation and clear error responses | Responsive frontend is included |
| Performance | Indexes, pagination, WAL and short write transactions | No large-scale capacity claim without load testing |

## 11. Validation and acceptance examples

- An owner cannot retrieve or modify another owner's vehicle.
- A future fuel date, decreasing odometer or zero litres is rejected.
- A baseline full fill followed by a partial and final full fill calculates 15 km/litre in the example above.
- An incomplete interval does not change measured mileage.
- Exactly a 15% mileage decline triggers the decline rule.
- Repeated reminder checks do not duplicate notifications.
- Reaching either maintenance limit produces a due state.
- Recording a matching service completes the schedule atomically.
- Monthly totals include all purchases and exclude records outside the chosen year.
- Empty reporting months return zero rather than disappearing.

These behaviors are verified by integration and core-logic tests in `tests/`.

## 12. Suggested demonstration sequence

Register → add vehicle → record three full-tank readings with partial fills → view mileage/trend → create a maintenance schedule → update odometer → view notification → record service → view monthly expenses.

This sequence demonstrates the core Software Engineering concepts: requirements, modular design, relational data modelling, authentication, validation, transaction integrity, rule-based processing and testing.
