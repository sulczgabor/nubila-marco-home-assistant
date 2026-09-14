# Claiming Marco rewards ($NB)

This has nothing to do with Home Assistant, but it was the other half of the same support ticket, and the confusion is universal: **the app shows your points, but claiming does not happen in the app.** The mobile app's Rewards tab has no claim button by design. Claiming is done on the web dashboard, and the step most people miss is linking the app account to the wallet.

The steps below are Nubila support's answer to us (September 2026), lightly reworded. Nubila may change the flow; if the dashboard looks different, trust the dashboard.

1. Open the airdrop page of the Nubila dashboard: `https://nubila.network/dashboard/airdrop`, then **Claim & Stake**. Type the address yourself rather than following a link from a message.
2. Connect an EVM wallet (MetaMask works) with the network set to **BNB Smart Chain**.
3. In the **"Nubila APP Account"** card click **"Connect App Account"**, enter the e-mail address of your app account and the verification code Nubila e-mails you.
4. Sign the verification message in your wallet. According to support this is a plain signature: free, no gas, it cannot move funds.
5. Your balance appears under **$NB Statistics**. Click **Claim $NB**.

Why step 3 matters: Marco rewards are tied to your **app account**, not to a wallet. If you connect MetaMask without linking the app account, the dashboard shows an empty account, because it has no way to know which device is yours. There is no pre-existing wallet on an e-mail-based account; you are binding one now, and any EVM wallet you control is fine.

Two cautions of our own, not from support:

* Read every wallet prompt. A signature request (no gas, no value) is expected in step 4. The claim in step 5 is an on-chain transaction on BNB Smart Chain and will cost a small amount of BNB.
* Nubila support answered us from `service@nubila.ai`; they said no Discord ticket is needed, e-mail works.
