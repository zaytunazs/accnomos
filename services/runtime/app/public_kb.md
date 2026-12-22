# Accnomos: what the public chat may say

This file is the only knowledge the "Ask about Accnomos" chat on the public website is given (`app/public_chat.py`).
Each `## Title {#id}` heading is one section; code picks the sections that match a question and passes only those to
the model. Write for customers: what the product does today, what it does not do, and nothing about how it was tested. Check a
claim against the code, `docs/HONESTY.md`, the pricing page and the privacy page before it goes in, and when one of those
changes, change it here. Keywords after "Keywords:" help retrieval and are not shown to visitors.

## What Accnomos is {#what-it-is}

Accnomos is bookkeeping software for UK small companies, sole traders, landlords and households who keep their own books. Its
rule is: AI proposes, you approve, code calculates. An AI model reads your receipts, invoices and credit notes and
proposes an entry; an entry waits for your Approve, unless you have switched on an Autopilot rule for that supplier. The
ledger, the VAT boxes and the tax figures are worked out by code, never by a model. Your books are files in your own
cloud storage, not in a database of ours. Accnomos is made by Zaytuna Business Services Ltd in the United Kingdom.
Keywords: about, overview, product, purpose, company, built, made, maker, behind, bookkeeping, accounting, software, app, sole trader, small business, self-employed, limited company, suitable, landlord, freelancer, contractor, personal

## Receipts, review and the ledger {#receipts-review}

You add a receipt by taking a photo in the Android app, uploading it on the web, dropping it into the 00 Inbox folder
of your books, or letting mailbox intake copy likely bills and receipts from your own email (switched on in Settings).
The phone and the web app work on the same files, so a receipt snapped on the phone waits on Review on the web too. The
AI reads the document into supplier, date, VAT number, net, VAT, total, lines and how it was paid. Code checks the
arithmetic, a second reading can check the first, and a review card shows the proposed entry with the reason in plain
English. You approve, edit or reject it. Approving writes a balanced ledger entry to your books and updates Books.xlsx, a
spreadsheet for your accountant. Corrections are new reversing entries, and there is an undo. PDFs and phone HEIC photos
are accepted; a multi-page PDF is read from page 1 only.
Keywords: receipt, receipts, scan, photo, upload, email, emails, mail, outlook, mailbox, mailboxes, intake, sync, invoice, bill, expense, review, approve, approval, card, ledger, entry, post, books, xlsx, spreadsheet, accountant, verifier, inbox, undo, pdf, heic

## VAT return and HMRC {#vat-hmrc}

The VAT return page shows the nine boxes for a period, worked out by code from your approved entries, with the entries
behind each box. Standard, cash accounting, flat rate and annual accounting schemes are covered. Sending a return
straight from Accnomos to HMRC is not available, for VAT or for Income Tax, so that button is greyed out. To file, use "File it yourself"
on the VAT page: it gives a bridging file (CSV or XLSX, the nine boxes in fixed cells) to upload to HMRC-recognised
bridging software, since a VAT return under Making Tax Digital can't be typed into HMRC's online account. For the
self-employed and landlords it gives the quarterly Income Tax figures to use in MTD software and the Self Assessment
figures box by box. Fuel scale charges are not calculated.
Keywords: vat, return, mtd, making tax digital, hmrc, submit, file, filing, boxes, nine, 9, box, bridging, quarter, period, deadline, obligations, flat rate, cash accounting, tax, income tax, self assessment, itsa

## Invoicing, bank, contacts and reports {#money-features}

Around the receipts sit the rest of a small business's books. Invoicing: create quotes and invoices with a PDF, send them
from your own mailbox after you confirm the email, record part payments, issue credit notes and set repeating invoices.
Bank: import a statement file and set rules, then match lines to invoices and bills. Contacts:
customers and suppliers with statements and ageing. Reports: profit and loss, balance sheet, trial balance, aged debtors
and creditors and VAT by period, with exports for an accountant or other accounting software. There is also an audit
trail, jobs and timesheets, vehicles and mileage, CIS, landlord property books, month-end checks, and payroll workings.
Payroll is worked out and exported; Accnomos does not send payroll (RTI) to HMRC. Books are kept in one currency: there
is no multi-currency bookkeeping.
Keywords: invoice, invoices, invoicing, quote, quotes, send, outlook, email, payment, part payment, credit note, refund, bank, statement, csv, import, reconcile, reconciliation, rules, contacts, customers, suppliers, duplicates, reports, profit, loss, balance sheet, aged, debtors, creditors, trend, audit, jobs, timesheets, mileage, vehicles, payroll, rti, cis, multi-currency, currency

## Private hire drivers {#drivers}

Private hire drivers can record the statements that Uber, Bolt, Addison Lee or another operator gives them. Upload a PDF
or photo, type the figures in, or let statements that come by email, such as Addison Lee's weekly invoices, be picked up
by email intake. The AI fills in the figures, code checks that they add up, and you check and save. Fares before
commission go in as sales, and commission, tolls and vehicle rent as costs. The Driving page also shows each platform's
year, a mileage log, how near your fares are to the VAT and Making Tax Digital limits, and the dates your licences, MOT
and insurance run out. Accnomos does not sign in to Uber, Bolt or Addison Lee and is not connected with them. The
statement form is not for drivers registered for VAT. Switch it on in Settings, Business, I drive private hire. It is on
the web, and works in a phone's browser.
Keywords: driver, drivers, driving, private hire, minicab, taxi, cab, uber, bolt, addison lee, freenow, free now, ola, fare, fares, commission, trip, trips, statement, weekly, earnings, pco, licence, mot, mileage

## Landlords {#landlords}

Landlords can keep a register of properties with joint owners' shares, record rent and costs in HMRC's property
categories, and see the profit and the tax reduction on mortgage interest. Add tenants to see rent due, rent received
and who is behind, and note the deposit and the scheme that protects it. Gas safety, electrical, EPC, insurance and
licence dates show the days left. Accnomos does not collect rent, write tenancy agreements, or check a deposit or
certificate with anyone. It does not send figures to HMRC. Switch it on in Settings, Business, I let property.
Keywords: landlord, landlords, rent, rental, tenant, tenants, tenancy, arrears, deposit, property, properties, let, letting, buy to let, hmo, gas safety, eicr, epc, certificate, mortgage interest

## Your own pension {#my-pension}

My pension keeps a record of your own pensions: what each is worth, the payments you and your employer make, the basic
rate tax relief a provider adds, and how much of the annual allowance is left. It can spot pension payments in your bank
statements. It is a record, not advice: Accnomos moves no money and does not connect to pension providers. Workplace
pensions for your staff are part of payroll.
Keywords: pension, pensions, sipp, retirement, contribution, contributions, annual allowance, tax relief, workplace pension, state pension

## PayPal {#paypal}

You can put your own PayPal.me link on your invoices, so a customer can pay from the PDF or email. Where Settings,
Business, Online payments offers Connect PayPal, you can also connect your own PayPal business account: invoices then
carry a PayPal pay link, customers' payments and PayPal's fees wait for your approval, Sync PayPal proposes entries from
your PayPal history, and bills you approved can be paid from your PayPal on their due date, with one switch that stops
every automatic payment. If Connect PayPal is not offered there, those tools are not switched on. The demo shows all of
them with PayPal's test service, where no real money moves.
Keywords: paypal, paypal.me, pay link, payment link, pay online, sync, fees, balance, tie-out, bill pay, payouts, pay suppliers, due date, upcoming payments, calendar, kill switch, dispute, chargeback, evidence, power grid

## Ask, chat and voice {#ask-chat-voice}

Signed in, the Ask page answers questions about your own books in plain English, such as how much VAT you owe and why.
The numbers are worked out by code from your ledger and the AI only writes the words; every figure in an answer is
checked against the code's facts. Each answer shows the files it used. You can also ask for actions, for example "send a
£100 invoice to JM Trading": code finds the customer and prices the lines, and a card waits for you to tap Approve before
anything happens. Voice questions are turned into text on Accnomos's own server and the recording is not kept. This
public chat is different: it only answers questions about Accnomos itself and never sees anyone's books.
Keywords: ask, question, questions, chat, chatbot, assistant, voice, speak, microphone, mic, actions, natural language, answer, grounded, figures

## Android app {#android}

There is an Android app with sign-in, receipt capture with the camera, Review, Ask with the microphone and action cards,
Home, the VAT return, and a More menu with Files, Contacts, Invoices, Jobs, Vehicles, Bank, Payroll, Reports and the audit
trail. Some tasks, such as detailed settings and reconciling, are on the web only. There is no iPhone app; the web app
works in an iPhone's browser.
Keywords: android, phone, mobile, app, play store, google play, camera, iphone, ios, apple, tablet

## Your data stays in your own storage {#your-data}

Your books live in your own cloud storage: Microsoft OneDrive if you sign in with Microsoft, or Google Drive if the
sign-in page offers Continue with Google and you choose it. They are in an Accnomos folder, with folders from 00 Inbox to
07 Reports, Books.xlsx and a _System folder holding the ledger. Accnomos keeps no copy of your books. What we do keep is a small account record: your
email, plan, trial dates and usage counts, as the privacy page explains. To leave, disconnect; your files stay in your storage. Settings,
Your data exports everything as one zip with CSVs. Server access logs (IP address, path, time) are kept for up to 30 days
for security. No data is sold and there is no advertising. Dropbox is not supported.
Keywords: data, privacy, private, onedrive, microsoft, storage, stored, store, where, keep, database, delete, export, leave, gdpr, permissions, security, secure, safe, google drive, google, dropbox, cloud, logs

## When you can use it {#availability}

You can use it now: try the demo with the fictional sample books without signing in, or sign in with a Microsoft account
to keep your own books in your OneDrive. A 3-month free trial starts when you first sign in and needs no card.
Keywords: when, release, released, available, availability, ready, use it, start using, open, date

## Signing in and getting started {#getting-started}

You can look around without an account: "Try the demo" opens the app with a fictional company's books (Bramblewood
Joinery Ltd, labelled SAMPLE), and there is a personal demo with a fictional household. To use your own books, sign in with a
Microsoft account (personal or work), or with Google where the sign-in page offers it. The connect steps create your
Accnomos folder and ask for your business name, VAT number and VAT period. An empty folder can be filled with the sample
books to try things out.
Keywords: sign in, login, log in, account, register, sign up, start, getting started, setup, set up, try, demo, sample, microsoft account, onboarding, connect

## The AI {#ai-models}

Accnomos AI reads documents, answers Ask and words the summaries; code does every calculation and checks every figure
the AI writes. It runs on Accnomos's own server. If that server cannot answer, or cannot
read a document clearly, the document or question goes to a backup AI provider under contract, which may not train its models on it; the privacy page names each one. A second reading can
check the key fields of a document, and anything the two readings disagree on waits for you. You can instead point
Accnomos at an AI running on your own hardware, or use your own API key, in Settings.
Keywords: ai, model, models, which models, open weights, voice, transcribe, speech, image, crop, gpu, local, key, api key, which ai, ai models, meta, muse, glimmer, spark, sam

## How accurate it is {#accuracy}

The AI can misread a total, a date or a VAT number, most often on crumpled photos or faint print. In our own tests on 200
clean and 200 messy made-up documents, every field was read right on 85 % and 80 % of them; real phone photos can score
lower. That is why code checks each reading and every proposal waits for your approval: a wrong reading is something you
see on the card before it reaches your books.
Keywords: accurate, accuracy, mistakes, errors, wrong, reliable, reliability, trust, measured, eval, evaluation, results, percent, speed, fast, slow, how long, seconds

## Autopilot {#autopilot}

Autopilot is off by default. When you turn it on (level L2), it may post a purchase without your tap, but only for a
supplier you have a rule for and only when every check passes, and every Autopilot post can be undone. Everything else still
waits for you. Accnomos never sends emails from your inbox on its own; inbox triage only drafts.
Keywords: autopilot, automatic, automation, auto, without approval, rules, hands-free, automatically

## What Accnomos does not do {#status}

Not included in Accnomos: sending VAT or Income Tax returns straight to HMRC (you file with a bridging file or MTD
software), payroll submissions to HMRC (RTI), multi-currency books, an iPhone app, and connections to online shops other
than eBay. Some connections, such as PayPal and bank feeds, appear in Settings only where they are switched on. If you
rely on one particular feature, try it in the demo or ask the team before you move your books.
Keywords: status, limitations, limits, gaps, missing, not built, not included, roadmap, honest, works, working, stable, amazon, shopify, bank feed, bank feeds, open banking

## Pricing and the free trial {#pricing}

Every account starts with a 3-month free trial with no card. After that there are three plans: Starter at £10,
Comprehensive at £20 and Ultimate at £50 a month, plus VAT, with 2 months free if you pay yearly. They differ in how many
documents, questions, invoices, users and employees are included; the pricing page at accnomos.com/pricing has the table. If a
trial ends without a plan, the books become read-only: you can still view and export everything, and nothing is
deleted. The demo is free and needs no account.
Keywords: price, pricing, cost, costs, free, pay, paid, plan, plans, subscription, buy, purchase, how much, trial, licence, license, cancel, starter, comprehensive, ultimate, join, sign up, signup

## Your accountant {#accountant}

In Settings, Your accountant, you can invite your own accountant by email, view only or view and edit: your Accnomos
folder in OneDrive is shared with their Microsoft account and they open your books in the Accountant portal, which
lists the clients who shared books with them. Removing access stops the sharing. Separately, where the server offers
it, you can opt in to reviews by Accnomos accountants, the accounting team of the people who run Accnomos: you read
what they can see before agreeing, and Stop reviews removes the sharing at once. They never submit anything to HMRC
for you and never move money. Accountants can leave queries on a transaction or document, which you answer in
Settings; with edit access, every change they make is recorded in your audit trail under their name.
Keywords: accountant, accountants, bookkeeper, review, reviews, reviewed, check my books, invite, share, sharing, portal, panel, queries, query

## Security {#security}

Requests are protected: credentials are kept out of logs, request sizes are capped, there is a per-address rate limit, and
cross-origin access is limited to the app's exact address. The service that works on your books keeps no copy of them.
Ledger entries are never edited or deleted, only corrected with new reversing entries, though the files are yours and
are not cryptographically sealed.
Keywords: security, secure, hacking, encryption, tokens, passwords, password, relay, audit, penetration, safe, protect, attack

## Contacting the team {#contact}

Accnomos is made by Zaytuna Business Services Ltd in the United Kingdom. For anything this chat cannot answer, such as
a specific business situation, partnership, accessibility needs or support, email the team at the contact address
shown under the chat. This chat cannot give tax, legal or accounting advice for your own situation.
Keywords: contact, email, support, help, team, talk, human, person, company, zaytuna, advice, partnership, accessibility
