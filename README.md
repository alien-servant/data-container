# RuView Orbit

[Run in a private Codespace](https://codespaces.new/alien-servant/data-container)

The Docker service runs the native RuView sensing server with synthetic input, the AMSAT packet simulator and a cached SatNOGS catalog. Run `docker compose up --build` on Linux x86-64 and open http://127.0.0.1:8787. Keep any forwarded port private. Use Stop both to close the current terminal and stop the native process. Other browser tabs are independent. Shut down the entire container with `docker compose down`. The dashboard is available on loopback. Outbound networking is available to the container.

## Privacy boundary

Use test data only. No radio or sensor port is exposed. The packet simulator keeps text in the browser. The server only returns synthetic readings and public files. A machine administrator can inspect an ordinary container or change the code it serves. Never send private data or keys to this demo. For real private processing use an attested confidential VM, verify the image and endpoint from a trusted device before releasing keys, encrypt inputs through to that VM and keep logs and storage free of plaintext. This deployment does not establish that trust.

## Sources

[RuView](https://github.com/ruvnet/RuView) under MIT, [AMSAT Packet Terminal](https://github.com/alien-servant/amsat-packet-terminal), filtered [SatNOGS](https://db.satnogs.org/) catalog by SatNOGS contributors under [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/). Frequencies are reference values. Simulation sends nothing over radio.

