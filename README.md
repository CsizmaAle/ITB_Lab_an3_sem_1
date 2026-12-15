# ITB_Lab_an3_sem_1
Teme de laborator pentru ITB(Introducere in Tehnologii Blockchain)

## Unit_02
comanda pentru rulat main:
``` bash
clang -Wall main.c merkle_tree.c -o output/merkle ; ./output/merkle
```


## Unit_03
```bash
cd /Users/batman/devGithub/ITB_Lab_an3_sem_1/Unit_03
source venv/bin/activate

python smtp_server.py      # terminal 1
ngrok tcp 2525             # terminal 2

python smtp_client.py <COD>

```


## Unit_06
```bash
docker build --target btcdeb -t btcdeb \
  --build-arg FORK_REF=f46ae488761222df12430b4cb3ebaa16ee92810f \
  --build-arg UPSTREAM_REF=675b7820f0eec8a76f68ade7ea35974a561d49dd \
  Unit_06


docker run --rm --network none -v "$PWD:/work:ro" btcdeb bash -c "
sed 's/A\{66\}/026ff1e0f79b224f8ef5497c6a14fce596c1ae8bd49fd241613ce4d32af18289f6/g' /work/bitcoin_challenge.sh > /tmp/r.sh
printf 'run\nexit\n' | script -qec 'bash /tmp/r.sh' /dev/null
"

```