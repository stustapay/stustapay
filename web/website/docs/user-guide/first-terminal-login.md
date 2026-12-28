---
sidebar_position: 1
---

# Setting Up the First Terminal and Login

This guide takes you from an empty event to the first person logged in at a terminal.
After that, you can create further users directly at the terminal.

You will:

1. add the NFC chips to the event
2. create a terminal and register it
3. scan a chip to find out its UID
4. create a user account and assign the chip to it
5. log in at the terminal

## Before you start

You need:

- an account for the administration portal with administration rights for your event. You get this from whoever runs your StuStaPay server.
- an Android device with NFC and the StuStaPay app installed
- a programmed NFC chip and its PIN, which is usually printed on the back
- the two secret keys and the list of PINs your chips were programmed with, see [NFC Tag Production](./nfctags.md)

Do all steps in the administration portal **at your event**: open the event in the navigation tree on the left and use the menu entries below it.
A new installation already contains an event called `event`.

## 1. Add the NFC chips

Terminals need the secret keys to read chips. Without them, a registered terminal cannot load its configuration.

1. Open **User Tags** and select the **Upload secret** tab.
2. Enter a description and both keys. Enter the keys without spaces.
3. Click **Save**.

![Form for uploading the chip secret](./img/first-terminal-login/chip-secret.png)

Then import the PINs:

1. Select the **Create new tags** tab.
2. Under **Secret these tags use**, select the secret you just created.
3. Upload the CSV file with the PINs. It needs a column called `pin`.
4. Check the preview and click **Save**.

![Importing chip PINs from a CSV file](./img/first-terminal-login/chip-import.png)

## 2. Create and register the terminal

1. Open **Terminals**, select the **Terminals** tab and click **Add**.
2. Enter a name and click **Save**.
3. If the page keeps loading after saving, select the **Terminals** tab again.
4. Click the new terminal in the list. Its page shows a QR code.

![Terminal page with the registration QR code](./img/first-terminal-login/terminal-qr.png)

On the Android device:

1. Open the StuStaPay app. A new device shows "not registered".
2. Go to **Settings** → **Core Connection**.
3. Tap **Scan Registration QR Code** and scan the code from the terminal page.

The terminal does not need a till for logging in. You only need to assign one, using **Switch till** on the terminal page, before you can sell anything.

## 3. Find out the UID of a chip

1. In the app, open **User** and tap **Login**.
2. Hold the chip to the device.

The login fails because the chip does not belong to a user yet. This is expected.
The app now shows the chip's **Tag UID** below the login button. Write it down, or keep the screen open for the next step.

## 4. Create a user and assign the chip

### Create the user

1. In the administration portal, open **Users** and click **Add**.
2. Enter a login, display name and password.
3. Leave **User Tag Uid** and **User Tag Pin** empty and click **Save**. You assign the chip in the next step.

![Form for creating a user](./img/first-terminal-login/user-create.png)

:::note

Create the user at your event, not at `root`. Chips belong to an event and cannot be assigned to users at `root`, so the account of your server administrator may not work for this.

:::

### Assign the chip

1. Open the user from the list and click **Edit**.
2. Enter the UID from the app as **User Tag Uid**.
3. Enter the PIN of the chip as **User Tag Pin**.
4. Click **Update**.

![Assigning a chip to an existing user](./img/first-terminal-login/user-edit-chip.png)

Check that the user page now shows a **User Tag ID**. If it says "No Tag assigned", see [Troubleshooting](#troubleshooting).

### Assign a role

1. Open **Role Assignments** and click **Add**.
2. Select the user and a role, then click **Save**.

![Assigning a role to a user](./img/first-terminal-login/role-assign.png)

The first user needs a role with the **terminal login** privilege, for example `finanzorga`.
Roles that only have the **supervised terminal login** privilege, such as `cashier`, can only log in while someone with the terminal login privilege is already logged in at that terminal.

## 5. Log in

In the app, open **User**, tap **Login** and scan the chip again. If the user has several roles, choose one.

The first user is now logged in. If their role has the **create users** privilege, as `finanzorga` does, they can add more people under **User** → **Create User** by scanning their chips. There is no need to copy UIDs by hand anymore.

## Troubleshooting

| Problem                                                             | Likely cause                                                                                                             |
| ------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------ |
| The terminal is registered but reports `UserTagSecret not found`    | The event has no chip secret yet. See [step 1](#1-add-the-nfc-chips).                                                    |
| The app says the user with this tag "is not known"                  | The chip is not assigned to a user. See [step 4](#4-create-a-user-and-assign-the-chip).                                  |
| The app says "User does not have permission to login at a terminal" | The user has no role that allows logging in at a terminal.                                                               |
| The app says "You can only be logged in by a supervisor"            | The user's role only has the supervised terminal login privilege.                                                        |
| The user page still says "No Tag assigned" after updating           | The PIN is missing, mistyped or not imported, the chip still belongs to another user, or the user was created at `root`. |
