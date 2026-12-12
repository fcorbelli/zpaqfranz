# zpaqfranz: privacy

zpaqfranz is a program that runs on your computer. It has no server, no account, no telemetry: the author receives nothing.

There are only two exceptions, in which the hosting service can see the IP address of your connection:

- the `update` command (it updates the Windows EXE by itself, or gets the latest *nix version);
- a version that is not the `-full` one, whose kickstart downloads some DLLs from my site.

This cannot be avoided when you download something from the Internet. Nothing is sent from your computer: not even the version of the program, nothing at all.

And it is always something you ask for yourself: updating the program, or using a DLL that is not linked statically.

### zpaqfranz, by itself, **never** "phones home": it does so only when you ask it to.

You can check what I say in the source.

## cloudgoogle and work google (Google Drive)
Spiegone here https://github.com/fcorbelli/zpaqfranz/wiki/Google-backup

- The files of your backups go **only** from your computer to **your** Google Drive, through Google's API. With `-key` (and/or `-franzen`) they are encrypted on your computer before they leave it. HIGHLY RECOMMENDED, ALWAYS!
- zpaqfranz asks Google only for the permission `drive.file`: it can see, create and delete **only the files it made itself** on your Drive. It cannot see the rest of your Drive, your e-mail, your contacts or anything else.
- zpaqfranz reads from your Google account only the e-mail address of the account and the free space of the Drive, to show them to you.
- The authorization (the "token") is a file on your computer. It is sent to nobody but Google. Deleting it, or removing the access at https://myaccount.google.com/connections, ends the access.
- zpaqfranz deletes nothing on your Drive: deleting old backups is up to you, from the browser. It is my design choice.

## Your own Google Cloud project

- Since version 66.4 you can create **your own** Google Cloud project and use it for the backups, cutting loose completely from **mine** (the one built into zpaqfranz).
- How to do it, step by step: https://github.com/fcorbelli/zpaqfranz/wiki/Google-backup-on-your-own-project
- If you use zpaqfranz with an OAuth client of your own project (`-googleclient`), this page may be given as the privacy policy of that app: the data still go only between your computer and your Drive.

## Contact

https://github.com/fcorbelli/zpaqfranz/issues
