# Technical report

After the restart, training was stable.

Run pre-a was trained on 189B tokens and run pre-c on 105B tokens.

Run pre-a was trained on datasets D1, D2 and D3.

Run pre-a started on 16 March 2025.

Training was restarted because of a hardware failure.

The final checkpoint of pre-c scores 56.4% on ARC-Challenge.

Dataset D3 was dropped from the training data at the restart.

Run pre-b started on 29 March 2025.

Run pre-a used 32 nodes.

The final checkpoint of pre-c scores 77.7% on HellaSwag.

Pretraining consisted of two runs, pre-a and pre-c.

Training restarted from the step-40,000 checkpoint at half the previous learning rate.
