> [!NOTE]  
> This file was written by Claude Sonnet 5.5. The steps were validated by [Syed Taha](https://github.com/syedtaha22)

# Reproduction changelog

This file records everything done in a checkout of the upstream repository to run ShadeWatcher: the steps, and every
deviation from the upstream instructions. Commands run from the root of the upstream checkout made under Steps.

## Upstream

- Repository: https://github.com/jun-zeng/ShadeWatcher (cloned 2026-11-09)
- Commit: 8abdfb41bd16df9b283e38b6832cda63dcb27c64 (2023-06-06)
- Scope: the parser (`parse/`) and the recommender (`recommend/`), run on the data the repository ships
  (`data/examples`, `data/encoding/test`) and on DARPA TC E3 TRACE.
- Patches: none. No file of the repository is modified. `experiments/reproduction/ST-015_zeng2022shadewatcher/` holds
  `env.sh`.

## Machine

- OS: Ubuntu 24.04.4 LTS
- Processor: Intel Core i9-13900HX
- RAM: 15 GiB
- GPU: NVIDIA GeForce RTX 4060 (8 GiB)

## Steps

Get the upstream code at the commit named above. Every later command runs from the root of the upstream checkout,
`ShadeWatcher/`:

```bash
git clone https://github.com/jun-zeng/ShadeWatcher.git
cd ShadeWatcher
git checkout 8abdfb41bd16df9b283e38b6832cda63dcb27c64
```

1. Set the paths and add the library-path script. `$PARIAH` is a checkout of https://github.com/syedtaha22/pariah,
   and `$DATA` is a folder that holds the file downloaded in a browser in step 7:

   ```bash
   export PARIAH=/path/to/pariah
   export FILES=$PARIAH/experiments/reproduction/ST-015_zeng2022shadewatcher
   export DATA=/path/to/the/folder/with/the/downloaded/files
   mkdir -p logs && cp $FILES/env.sh logs/env.sh
   ```

   - `logs/env.sh` sets the variables of the library-path step of [docs/parser_setup.md][parser-setup-path] for the
     paths inside the container. Every command in the container sources it.

2. Start the container:

   ```bash
   docker run -d --name shadewatcher --memory 7g --memory-swap 7g --oom-score-adj 1000 \
     -v "$PWD":/work/ShadeWatcher -w /work/ShadeWatcher ubuntu:16.04 sleep infinity
   ```

   - `-v "$PWD":/work/ShadeWatcher`: the checkout is visible in the container at `/work/ShadeWatcher`.
   - `ubuntu:16.04`: the [README.md][readme] of the upstream repository names Ubuntu 16.04.3 LTS. The image is 16.04.7.
   - `--memory 7g --memory-swap 7g --oom-score-adj 1000`: the container is limited to 7 GB of memory without swap, and
     when memory runs out the kernel kills its processes before any process of the host.

3. Install the packages the setup documents take from apt, the neo4j PPA (item 3 of [docs/parser_setup.md][parser-setup]) and g++ 8 from
   the toolchain PPA. Open a root shell in the container and run:

   ```bash
   docker exec -it shadewatcher bash
   ```

   ```bash
   apt-get update
   apt-get install -y software-properties-common ca-certificates
   add-apt-repository -y ppa:cleishm/neo4j
   add-apt-repository -y ppa:ubuntu-toolchain-r/test
   apt-get update
   apt-get install -y build-essential wget git pkg-config libssl-dev libpq-dev libjsoncpp-dev bzip2 xz-utils m4 \
     python3 neo4j-client libneo4j-client-dev g++-8 autoconf automake libtool bison flex texinfo \
     zlib1g-dev libffi-dev libbz2-dev libreadline-dev libsqlite3-dev liblzma-dev
   ```

   - `g++-8`: item 2 of [docs/parser_setup.md][parser-setup-gcc] (optional) builds g++ 8.4.0 from source. This run
     installs the package `g++-8` of the toolchain PPA instead, which is g++ 8.4.0 as well. The build from source
     stops in a new container with `error: #error "Unable to find a suitable type for HOST_WIDE_INT"`.

4. Build the parser libraries (items 1 to 8 of [docs/parser_setup.md][parser-setup-libs]) with g++ 8. Leave the
   root shell and open a shell as user 1000, which also runs steps 5 and 6:

   ```bash
   docker exec -u 1000:1000 -e HOME=/tmp -it shadewatcher bash
   ```

   ```bash
   . logs/env.sh
   mkdir -p $LIB_INSTALL_PATH/lib/bin
   ln -s /usr/bin/g++-8 $LIB_INSTALL_PATH/lib/bin/g++
   ln -s /usr/bin/gcc-8 $LIB_INSTALL_PATH/lib/bin/gcc
   cd $LIB_INSTALL_PATH

   git clone https://github.com/jtv/libpqxx.git && cd libpqxx && git checkout 7.7.5
   CXX="g++ -std=c++17" ./configure --disable-documentation --prefix=$LIB_INSTALL_PATH && make -j8 && make install && cd ..

   wget -O libconfig-1.7.2.tar.gz https://github.com/hyperrealm/libconfig/archive/refs/tags/v1.7.2.tar.gz
   tar xzf libconfig-1.7.2.tar.gz && cd libconfig-1.7.2
   autoreconf -fi && ./configure --prefix=$LIB_INSTALL_PATH && make -j8 && make install && cd ..

   (cd include && wget https://raw.githubusercontent.com/nlohmann/json/develop/single_include/nlohmann/json.hpp)

   git clone https://github.com/edenhill/librdkafka.git && cd librdkafka
   ./configure --prefix=$LIB_INSTALL_PATH --disable-ssl && make -j8 && make install && cd ..
   ```

   - `g++` and `gcc` links: the Makefiles call `g++`, and the links make that g++ 8.
   - libpqxx: item 4 of [docs/parser_setup.md][parser-setup-libpqxx] checks out `master`, which needs C++20. g++ 8.4
     does not support it: `configure: error: *** A compiler with support for C++20 language features is required.`
     Tag 7.7.5 is used instead, the newest tag before the last ShadeWatcher commit (2023-06-06). It needs C++17, and
     `configure` fails with the default `-std` of g++ 8.4 (`configure: error: This libpqxx version needs at least
     C++17.`), so it runs with `CXX="g++ -std=c++17"`.
   - libconfig: the download URL in item 5 of [docs/parser_setup.md][parser-setup-libconfig] returns 404
     (`wget https://hyperrealm.github.io/libconfig/dist/libconfig-1.7.2.tar.gz` gives `HTTP/1.1 404 Not Found`), so
     the source comes from the GitHub tag `v1.7.2`. It has no `configure` script, so `autoreconf -fi` creates it.
   - librdkafka: `--disable-ssl` is added because the current master (2.16, 2026-10-14) needs OpenSSL 1.1 or newer
     and Ubuntu 16.04 has 1.0.2g: `rdkafka_ssl.c:1679: undefined reference to 'SSL_CTX_use_cert_and_key'`. Only
     `driverkafka` in [parse/Makefile][parse-makefile] uses librdkafka, and it is not built.

5. Build the parser:

   ```bash
   cd /work/ShadeWatcher
   . logs/env.sh
   cd parse && make -j8
   ```

6. Build Python 3.6.5 from source and create the environment. The packages are those of
   [docs/recommendation_setup.md][recommendation-setup], in its order:

   ```bash
   cd /work/ShadeWatcher
   . logs/env.sh
   cd $LIB_INSTALL_PATH && wget https://www.python.org/ftp/python/3.6.5/Python-3.6.5.tgz && tar xzf Python-3.6.5.tgz
   cd Python-3.6.5 && ./configure --prefix=$LIB_INSTALL_PATH/python3.6.5 && make -j6 && make install
   cd /work/ShadeWatcher && lib/python3.6.5/bin/python3.6 -m venv .venv && . .venv/bin/activate
   pip install --upgrade pip
   pip install tensorflow_gpu==1.14 numpy==1.19.2 scipy==1.5.3 scikit-learn==0.19.0 tqdm colorlog
   ```

   - Python 3.6.5: [docs/recommendation_setup.md][recommendation-setup] names it and uses virtualenvwrapper. Ubuntu 16.04 provides Python 3.5, and the deadsnakes
     PPA no longer publishes 3.6 for 16.04 (`E: Couldn't find any package by glob 'python3.6-dev'`). The environment
     is a `venv` in `.venv` instead of a virtualenvwrapper environment.
   - `tensorflow_gpu==1.14` installs and imports, and `tf.test.is_gpu_available()` returns `False`: TensorFlow 1.14
     needs CUDA 10, and the container has no NVIDIA runtime. The recommender runs on the CPU.

7. Place the TRACE data on the host. The archive was downloaded in a browser from the Google Drive folder of the DARPA
   Transparent Computing release (https://drive.google.com/drive/folders/1QlbUFWAGq3Hpl8wVdzOdIoZLFxkII4EK) and is in
   `$DATA` ([Checksums][sha]):

   ```bash
   mkdir -p data/darpa/e3/trace/b
   tar xzf $DATA/ta1-trace-e3-official-1.json.tar.gz -C data/darpa/e3/trace/b
   ```

8. Run the examples of [docs/parsing.md][parsing] and [docs/recommending.md][recommending], in a shell as user 1000 in the container:

   ```bash
   docker exec -u 1000:1000 -e HOME=/tmp -it shadewatcher bash
   ```

   ```bash
   . /work/ShadeWatcher/logs/env.sh
   cd /work/ShadeWatcher/data/examples && tar xzf nano_scp_1.tar.gz && tar xzf vim_gcc_1.tar.gz && cd ../../parse
   ./driverbeat -trace ../data/examples/nano_scp_1
   ./driverbeat -trace ../data/examples/vim_gcc_1
   ./driverdar -dataset e3_trace -trace ../data/darpa/e3/trace/b/ta1-trace-e3-official-1.json
   ./driverdar -dataset e3_trace -trace ../data/darpa/e3/trace/b/ta1-trace-e3-official-1.json -multithread 8
   cd ../recommend && . ../.venv/bin/activate
   python driver.py --dataset test --epoch 1000 --show_val --show_test
   ```

## Added files

| Path | What |
| --- | --- |
| `logs/env.sh` | Library paths of the container (step 1) |

## Results

All commands of step 8 ran to completion. The numbers below are compared with the expected output printed in
[docs/parsing.md][parsing] and [docs/recommending.md][recommending]. Every parser run prints
`Neo4j Connection failed: Connection refused`, which the documents do not show. No Neo4j server runs.

### Parser, `nano_scp_1` (`driverbeat`)

| | Events | Edges | Noisy events | Proc | File | Socket | Nodes |
| --- | --- | --- | --- | --- | --- | --- | --- |
| [docs/parsing.md][parsing] | 68783 | 5945 | 11507 | 605 | 953 | 3 | 1561 |
| This run | 68783 | 5945 | 11507 | 605 | 953 | 3 | 1561 |

### Parser, DARPA TRACE `ta1-trace-e3-official-1.json` (`driverdar`)

| | Events | Edges | Noisy events | Proc | File | Socket | Nodes |
| --- | --- | --- | --- | --- | --- | --- | --- |
| [docs/parsing.md][parsing] | 2659722 | 128486 | 2240649 | 398659 | 55737 | 25124 | 479520 |
| This run, one thread | 2659722 | 128486 | 2240649 | 398659 | 55737 | 25124 | 479520 |
| This run, 8 threads | 2659722 | 128486 | 2240649 | 398659 | 55737 | 25124 | 479520 |

### Parser, `vim_gcc_1` (`driverbeat`)

The folder holds two files, `auditbeat.1` (78 KB) and `auditbeat` (88 MB), and the driver processes both. The first
reports 0 events and 0 edges. The second reports 112466 events, 11294 edges, 21060 noisy events, 828 processes, 1488
files, 1 socket and 2317 nodes. [docs/parsing.md][parsing] gives no expected numbers for this example.

### Recommender, `--dataset test`

| | Epoch 1000 loss | Validation `tn_b` / `fp_b` | Test `tn_b` / `fp_b` |
| --- | --- | --- | --- |
| [docs/recommending.md][recommending] | 0.00469 | 55 / 8 | 55 / 7 |
| This run | 0.00468 | 55 / 8 | 55 / 7 |

## Checksums

The authors publish no checksums. The file downloaded in a browser (step 7):

| File | Size (bytes) | SHA-256 |
| --- | --- | --- |
| `ta1-trace-e3-official-1.json.tar.gz` | 1281892428 | `9f814e138582b7fc2ba9edfcff492250a814f3da719c45e0508cee61834dfff7` |

[sha]: #checksums
[parser-setup]: https://github.com/jun-zeng/ShadeWatcher/blob/8abdfb41bd16df9b283e38b6832cda63dcb27c64/docs/parser_setup.md#L22
[parser-setup-gcc]: https://github.com/jun-zeng/ShadeWatcher/blob/8abdfb41bd16df9b283e38b6832cda63dcb27c64/docs/parser_setup.md#L10
[parser-setup-libs]: https://github.com/jun-zeng/ShadeWatcher/blob/8abdfb41bd16df9b283e38b6832cda63dcb27c64/docs/parser_setup.md#L4-L73
[parser-setup-libpqxx]: https://github.com/jun-zeng/ShadeWatcher/blob/8abdfb41bd16df9b283e38b6832cda63dcb27c64/docs/parser_setup.md#L29
[parser-setup-libconfig]: https://github.com/jun-zeng/ShadeWatcher/blob/8abdfb41bd16df9b283e38b6832cda63dcb27c64/docs/parser_setup.md#L41
[parser-setup-path]: https://github.com/jun-zeng/ShadeWatcher/blob/8abdfb41bd16df9b283e38b6832cda63dcb27c64/docs/parser_setup.md#L75
[recommendation-setup]: https://github.com/jun-zeng/ShadeWatcher/blob/8abdfb41bd16df9b283e38b6832cda63dcb27c64/docs/recommendation_setup.md
[parsing]: https://github.com/jun-zeng/ShadeWatcher/blob/8abdfb41bd16df9b283e38b6832cda63dcb27c64/docs/parsing.md
[recommending]: https://github.com/jun-zeng/ShadeWatcher/blob/8abdfb41bd16df9b283e38b6832cda63dcb27c64/docs/recommending.md
[parse-makefile]: https://github.com/jun-zeng/ShadeWatcher/blob/8abdfb41bd16df9b283e38b6832cda63dcb27c64/parse/Makefile
[readme]: https://github.com/jun-zeng/ShadeWatcher/blob/8abdfb41bd16df9b283e38b6832cda63dcb27c64/README.md#L3
