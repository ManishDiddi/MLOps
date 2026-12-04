"""Draws the architecture diagrams used in MLOps_Cheatsheet.md.

Needs Graphviz (brew install graphviz) and the `diagrams` package (pip install diagrams).
Run from anywhere:  python cheatsheet_diagrams/make_diagrams.py   → PNGs land next to this file.

Edge colours (same in every diagram):
  blue   = a user/client request          orange = build & deploy
  grey   = data / artifacts moving        red dashed = rollback / failure path
  dotted = permission or control, not traffic
"""
import os
from pathlib import Path

import graphviz
from diagrams import Cluster, Diagram, Edge
from diagrams.aws.analytics import Athena, GlueDataCatalog
from diagrams.aws.compute import ECR, EC2, EC2AutoScaling, ElasticContainerServiceService, Fargate, Lambda, ApplicationAutoScaling
from diagrams.aws.general import Client, InternetAlt1, User, Users
from diagrams.aws.integration import EventbridgeScheduler
from diagrams.aws.management import Cloudwatch, CloudwatchAlarm, CloudwatchLogs
from diagrams.aws.ml import Sagemaker, SagemakerModel, SagemakerNotebook, SagemakerTrainingJob
from diagrams.aws.network import ALB, APIGateway, Endpoint, InternetGateway, NATGateway, Privatelink
from diagrams.aws.security import IAMRole
from diagrams.aws.storage import S3
from diagrams.onprem.ci import GithubActions
from diagrams.onprem.container import Docker
from diagrams.onprem.mlops import Mlflow
from diagrams.onprem.vcs import Github

os.chdir(Path(__file__).parent)

FONT = "Helvetica"
GRAPH = {"fontsize": "24", "fontname": f"{FONT} Bold", "pad": "0.9", "nodesep": "0.7", "ranksep": "1.0",
         "bgcolor": "white", "dpi": "110", "labelloc": "t", "splines": "spline"}
NODE = {"fontsize": "13", "fontname": FONT}
EDGE = {"fontsize": "12", "fontname": FONT}


def diagram(title, filename, direction="LR"):
    return Diagram(title, filename=filename, show=False, direction=direction, outformat="png",
                   graph_attr=GRAPH, node_attr=NODE, edge_attr=EDGE)


def req(label=""):
    return Edge(label=label, color="#1f6feb", fontcolor="#1f6feb", penwidth="2")


def build(label=""):
    return Edge(label=label, color="#d9822b", fontcolor="#b86e1f", penwidth="2")


def data(label=""):
    return Edge(label=label, color="#6e7781", fontcolor="#57606a", penwidth="1.6")


def back(label="", **attrs):
    return Edge(label=label, color="#cf222e", fontcolor="#cf222e", style="dashed", penwidth="2", **attrs)


def note(label="", **attrs):
    return Edge(label=label, color="#8c959f", fontcolor="#6e7781", style="dotted", penwidth="1.4", **attrs)


# 01 · The whole module: two ways to ship a model -------------------------------------------
with diagram("The whole MLOps module: two ways to ship a model on AWS", "01_ml_lifecycle"):
    with Cluster("Experiment (lec3, 5, 6)"):
        exp = Mlflow("Optuna + MLflow\ntune · track · register")
    users = Users("Clients")
    with Cluster("Era 1 · container stack you build yourself (lec2–12): model lives INSIDE the image"):
        gh = Github("Git / GitHub\nPR → master")
        ga = GithubActions("GitHub Actions\ntests + model gate")
        dk = Docker("Docker image\nFastAPI + model")
        ecr = ECR("ECR\nimage :git-sha")
        ecs = Fargate("ECS Fargate\n(or EC2)")
        alb = ALB("ALB")
    with Cluster("Era 2 · managed SageMaker platform (lec12–18): model lives in S3"):
        s3 = S3("S3\ntrain / validation")
        job = SagemakerTrainingJob("Training job")
        reg = SagemakerModel("Model Registry\nmodel.tar.gz versions")
        ep = Sagemaker("Endpoint\nreal-time / serverless")
        api = APIGateway("API Gateway\n+ Lambda")
    cw = Cloudwatch("CloudWatch\nmetrics · alarms · logs")

    exp >> data("best config") >> gh
    exp >> data("features + params") >> s3
    gh >> build() >> ga >> build("build") >> dk >> build("push") >> ecr >> build("deploy") >> ecs
    s3 >> data() >> job >> data() >> reg >> build("approve + deploy") >> ep
    users >> req() >> alb >> req() >> ecs
    users >> req() >> api >> req() >> ep
    [ecs, ep] >> note("observe") >> cw


# 02 · Decision tree ---------------------------------------------------------------------------
def decision_tree():
    g = graphviz.Digraph("02_deploy_decision_tree", format="png")
    g.attr(rankdir="TB", bgcolor="white", pad="0.5", nodesep="0.45", ranksep="0.6", dpi="110",
           fontname=f"{FONT} Bold", fontsize="24", labelloc="t",
           label="How do I deploy this model?\n ")
    g.attr("node", fontname=FONT, fontsize="13", style="filled,rounded", shape="box", margin="0.18,0.10",
           penwidth="1.4")
    g.attr("edge", fontname=FONT, fontsize="12", color="#57606a", fontcolor="#24292f", penwidth="1.4")

    q = {"shape": "diamond", "style": "filled", "fillcolor": "#ddf4ff", "color": "#0969da", "margin": "0.05"}
    leaf = {"fillcolor": "#dafbe1", "color": "#1a7f37"}
    g.node("q1", "Who calls\nthe model?", **q)
    g.node("q2", "Traffic\npattern?", **q)
    g.node("q3", "How much do you\nwant to manage?", **q)
    g.node("ui", "Streamlit / Gradio\nPOC or demo UI", **leaf)
    g.node("batch", "SageMaker Batch Transform\nS3 in → S3 out, no endpoint", **leaf)
    g.node("sl", "SageMaker Serverless endpoint\npay per request, cold start", **leaf)
    g.node("ecs", "FastAPI in Docker\nECS Fargate + ALB", **leaf)
    g.node("ec2", "Docker on EC2 + ALB\n+ Auto Scaling Group", **leaf)
    g.node("rt", "SageMaker real-time endpoint\n+ API Gateway + Lambda\n+ autoscaling", **leaf)

    g.edge("q1", "ui", "a human\n(demo)")
    g.edge("q1", "q2", "another\nprogram")
    g.edge("q1", "batch", "nobody waiting\n(score a file)")
    g.edge("q2", "sl", "rare or bursty,\nseconds of delay OK")
    g.edge("q2", "q3", "steady,\nlow latency")
    g.edge("q3", "ecs", "just my container")
    g.edge("q3", "ec2", "I need the host\n(GPU, agents)")
    g.edge("q3", "rt", "managed ML: training,\nregistry, features")

    with g.subgraph(name="cluster_addons") as c:
        c.attr(label="Then add, if the case needs it", fontname=f"{FONT} Bold", fontsize="15",
               style="rounded,dashed", color="#8c959f")
        addon = {"shape": "note", "style": "filled", "fillcolor": "#fff8c5", "color": "#9a6700"}
        c.node("a1", "Sensitive data?\n→ VPC-only SageMaker, private subnets,\nNAT + VPC endpoints, IAM role", **addon)
        c.node("a2", "Needs customer history?\n→ Feature Store: offline (training)\n+ online get_record (serving)", **addon)
        c.node("a3", "Frequent releases?\n→ CI/CD + model gate, Model Registry,\nblue/green + alarm auto-rollback", **addon)
    g.edge("ecs", "a1", style="invis")
    g.edge("ec2", "a2", style="invis")
    g.edge("rt", "a3", style="invis")
    g.render(outfile="02_deploy_decision_tree.png", cleanup=True)


decision_tree()


# 03 · ECS Fargate + ALB + CI/CD --------------------------------------------------------------
with diagram("Use case: containerized model API with CI/CD (ECS Fargate + ALB)", "03_ecs_fargate_cicd"):
    dev = User("Developer")
    clients = Users("Clients\n(partner bank)")
    with Cluster("GitHub"):
        repo = Github("repo\nPR / push to master")
        with Cluster("GitHub Actions"):
            test = GithubActions("test\npytest")
            gate = GithubActions("model-gate\nnew vs master's model")
            deploy = GithubActions("deploy\nmaster only")
            rollback = GithubActions("rollback\nmanual, input = SHA")
    with Cluster("AWS · us-west-2"):
        ecr = ECR("ECR\nimage :<git-sha>")
        logs = CloudwatchLogs("CloudWatch Logs")
        with Cluster("VPC 10.1.0.0/16"):
            igw = InternetGateway("Internet\ngateway")
            alb = ALB("ALB :80\nalb-sg: 80 from internet\nhealth check GET /health")
            svc = ElasticContainerServiceService("ECS service\ndesired count = 2\nreplaces stopped tasks")
            with Cluster("AZ us-west-2a · public subnet"):
                t1 = Fargate("Fargate task :8000")
            with Cluster("AZ us-west-2b · public subnet"):
                t2 = Fargate("Fargate task :8000")

    dev >> build() >> repo >> build() >> [test, gate]
    test >> build() >> deploy
    gate >> build() >> deploy
    deploy >> build("docker build + push") >> ecr
    deploy >> build("new task def revision") >> svc
    ecr >> data("image pull") >> svc
    svc >> note("starts") >> [t1, t2]
    rollback >> back("redeploy an old :sha\n(no rebuild)") >> svc
    clients >> req() >> igw >> req() >> alb
    alb >> req("task-sg: 8000\nfrom alb-sg only") >> t1
    alb >> req() >> t2
    [t1, t2] >> note() >> logs


# 04 · EC2 + ALB -------------------------------------------------------------------------------
with diagram("Use case: self-managed VMs (EC2 + ALB across two AZs)", "04_ec2_alb"):
    clients = Users("Clients")
    with Cluster("AWS · us-west-2"):
        with Cluster("VPC 10.0.0.0/16 · route 0.0.0.0/0 → IGW"):
            igw = InternetGateway("Internet\ngateway")
            alb = ALB("ALB :80\ntarget group: HTTP 8000\nhealth check /health")
            with Cluster("AZ us-west-2a · public subnet 10.0.1.0/24"):
                a = EC2("EC2 A · t3.micro\nDocker → FastAPI :8000")
            with Cluster("AZ us-west-2b · public subnet 10.0.2.0/24"):
                b = EC2("EC2 B · t3.micro\nDocker → FastAPI :8000")
        with Cluster("Supporting services"):
            ecr = ECR("ECR\nmilepost-ec2:v1")
            role = IAMRole("Instance role\nECR read + SSM")
            asg = EC2AutoScaling("Auto Scaling Group\nreplaces dead VMs\n(not built in class)")

    clients >> req("one DNS name") >> igw >> req() >> alb
    alb >> req("healthy targets only") >> a
    alb >> req() >> b
    # `x << edge << y` draws y → x but ranks y to the right, keeping these off the request path
    a << data("docker pull at boot\n(user_data)") << ecr
    b << data() << ecr
    a << note("instance profile") << role
    b << note() << role
    a << note("ALB only routes around\na dead VM; ASG replaces it") << asg
    b << note() << asg


# 05 · Private SageMaker platform --------------------------------------------------------------
with diagram("Use case: private ML platform for confidential data (SageMaker, VPC-only)", "05_sagemaker_private_platform", direction="TB"):
    laptop = Client("Laptop\nVS Code = UI only")
    internet = InternetAlt1("Internet\nPyPI, external APIs")
    with Cluster("AWS · us-west-2"):
        s3 = S3("S3 bucket\nraw/ train/ validation/")
        role = IAMRole("Execution role\ndecides what is ALLOWED")
        apis = Sagemaker("AWS APIs\nSageMaker · STS\nLogs · SSM")
        with Cluster("VPC 10.0.0.0/16 · Studio domain in VPC-only mode"):
            igw = InternetGateway("Internet\ngateway")
            nat = NATGateway("Regional\nNAT gateway")
            s3gw = Endpoint("S3 gateway endpoint\nroute-table based · free")
            with Cluster("Private subnets in AZ-a and AZ-b (no public IPs)"):
                space = SagemakerNotebook("Studio space\nJupyterLab / Code Editor\nml.m5.large")
                ifep = Privatelink("6 interface endpoints (ENIs)\nsagemaker.api · runtime · sts\nlogs · ssm · ssmmessages")

    space >> data("pip install") >> nat >> data() >> igw >> data() >> internet
    space >> data("boto3 → S3") >> s3gw >> data() >> s3
    space >> data("AWS API calls\n(private DNS)") >> ifep >> data("PrivateLink") >> apis
    laptop >> req("Open in VS Code via SSM session\n(no SSH, no public server)") >> space
    role >> note("authorizes") >> space


# 06 · One model, three serving modes ----------------------------------------------------------
with diagram("Use case: one trained model, three serving modes (SageMaker)", "06_sagemaker_serving_modes"):
    with Cluster("Train once (lec14)"):
        tr = S3("S3 train/ + validation/\nlabel first, no header")
        job = SagemakerTrainingJob("Training job\nXGBoost 1.7-1 · ml.m5.large\nspot optional")
        art = S3("S3\nmodel.tar.gz")
    model = SagemakerModel("SageMaker Model\nimage + artifact + role\n(metadata, no machine)")
    with Cluster("Real-time · steady traffic, low latency"):
        rt = Sagemaker("Real-time endpoint\ninstances always on\npay per instance-hour")
        aas = ApplicationAutoScaling("Auto scaling\nmin 1 · max 2\n300 invocations/min/instance")
    with Cluster("Serverless · rare or bursty traffic"):
        sl = Sagemaker("Serverless endpoint\n1024 MB · max concurrency 20\ncold start ~12 s, warm ~0.7 s")
    with Cluster("Batch · nobody waiting"):
        bin_ = S3("S3 batch-input/")
        bt = SagemakerTrainingJob("Batch Transform job\ntemporary compute")
        bout = S3("S3 batch-output/\none score per row")

    tr >> data() >> job >> data() >> art >> data() >> model
    model >> build("EndpointConfig (instances)\n→ Endpoint") >> rt
    model >> build("EndpointConfig (serverless)\n→ Endpoint") >> sl
    model >> build("TransformJob") >> bt
    aas >> note() >> rt
    bin_ >> data() >> bt >> data() >> bout


# 07 · Public real-time API --------------------------------------------------------------------
with diagram("Use case: public prediction API on SageMaker (risk badge on every product page)", "07_public_realtime_api"):
    users = Users("Website / partner")
    with Cluster("AWS · us-west-2"):
        api = APIGateway("API Gateway\nPOST /predict · public HTTPS\nthrottle 5 rps, burst 10 → 429")
        fn = Lambda("Lambda\nvalidate named JSON → 400\nbuild 18 ordered features")
        role = IAMRole("Lambda role\nsagemaker:InvokeEndpoint")
        with Cluster("SageMaker hosting"):
            rt = Sagemaker("Real-time endpoint\nblue/green on update")
            sl = Sagemaker("Serverless endpoint\nalternate backend")
            aas = ApplicationAutoScaling("Auto scaling")
        with Cluster("Monitoring"):
            cw = Cloudwatch("CloudWatch metrics\nInvocations · 4XX · 5XX\nModelLatency")
            alarm = CloudwatchAlarm("5XX alarm")

    users >> req() >> api >> req() >> fn >> req("invoke_endpoint\ntext/csv") >> rt
    fn >> req("switch via ENDPOINT_NAME\n(callers never notice)") >> sl
    role >> note() >> fn
    aas >> note() >> rt
    rt >> data() >> cw >> data() >> alarm
    alarm >> back("auto-rollback\nduring an update", constraint="false") >> rt


# 08 · Feature Store ---------------------------------------------------------------------------
with diagram("Use case: checkout prediction that needs customer history (Feature Store)", "08_feature_store"):
    with Cluster("Write features"):
        events = S3("Customer events\norder · return known +14 d")
    with Cluster("Feature group returns-customers · key customer_id · time event_time"):
        fg = Sagemaker("Feature Store\nput_record")
        online = Sagemaker("ONLINE store\nnewest row per customer")
        offline = S3("OFFLINE store (S3)\nevery historical row")
    with Cluster("Training path (lec15)"):
        glue = GlueDataCatalog("Glue catalog")
        athena = Athena("Athena SQL")
        pit = SagemakerNotebook("Point-in-time join\nevent_time < order_date")
        job = SagemakerTrainingJob("Training job")
    with Cluster("Live path at checkout (lec16)"):
        shopper = User("Shopper")
        app = Lambda("App / Lambda\n5 order + 4 customer + 9 one-hot\nunseen → training defaults")
        ep = Sagemaker("Real-time endpoint\nreturn probability")

    events >> data() >> fg
    fg >> data("sync") >> online
    fg >> data("async, minutes") >> offline
    offline >> data() >> glue >> data() >> athena >> data() >> pit >> data("honest CSV") >> job
    job >> build("model.tar.gz → deploy") >> ep
    shopper >> req() >> app
    online >> req("get_record ~10 ms") >> app
    app >> req("invoke_endpoint\n18 values, same order") >> ep


# 09 · Registry release + rollback -------------------------------------------------------------
with diagram("Use case: safe model release and rollback (Model Registry + endpoint update)", "09_model_registry_release"):
    with Cluster("S3 artifacts"):
        v1 = S3("v1/model.tar.gz\nval AUC 0.8817")
        v2 = S3("v2/model.tar.gz\nval AUC 0.9028")
    with Cluster("Model Registry · group hotel-cancellations"):
        p1 = SagemakerModel("version 1\nApproved · Production")
        p2 = SagemakerModel("version 2\nApproved → Rejected, Archived")
    with Cluster("Deployable resources (keep v1's for rollback)"):
        c1 = SagemakerModel("Model + config v1\nblue")
        c2 = SagemakerModel("Model + config v2\ngreen")
    ep = Sagemaker("Endpoint\nhotel-cancel")
    check = SagemakerNotebook("Replay 1,000 bookings\nneed FPR ≤ 15%, recall ≥ 50%\nv2: FPR 34% → FAIL")
    alarm = CloudwatchAlarm("5XX / latency alarm")

    v1 >> data("register") >> p1 >> build("create_model\nfrom package ARN") >> c1 >> build("1. serve v1") >> ep
    v2 >> data("register") >> p2 >> build() >> c2 >> build("2. update_endpoint → v2") >> ep
    ep >> data("predictions") >> check
    check >> back("3. rollback: update_endpoint → v1 config\n4. then mark v2 Rejected in the registry", constraint="false") >> ep
    ep >> data("metrics") >> alarm
    alarm >> back("auto-rollback", constraint="false") >> ep


# 10 · End-to-end reference --------------------------------------------------------------------
with diagram("Reference: a production ML system on AWS, everything together", "10_end_to_end"):
    dev = User("ML engineer")
    users = Users("Users / apps")
    with Cluster("Code"):
        gh = Github("GitHub")
        ga = GithubActions("Actions\ntests + model gate")
    with Cluster("AWS · private VPC"):
        with Cluster("Data & features"):
            lake = S3("S3 data lake")
            fs = Sagemaker("Feature Store\noffline + online")
        with Cluster("Train"):
            space = SagemakerNotebook("Studio space\ncheap dev box")
            sched = EventbridgeScheduler("Schedule\n(not built in class)")
            job = SagemakerTrainingJob("Training job\nspot")
        with Cluster("Govern"):
            reg = SagemakerModel("Model Registry\napprove · reject")
        with Cluster("Serve"):
            api = APIGateway("API Gateway")
            fn = Lambda("Lambda\nvalidate + get_record\n+ build features")
            ep = Sagemaker("Real-time endpoint\nblue/green · autoscaling")
            bt = Sagemaker("Batch Transform\nnightly scores")
        cw = Cloudwatch("CloudWatch\nmetrics · alarms · logs")

    dev >> build() >> gh >> build() >> ga >> build("deploy app code") >> fn
    dev >> build() >> space >> build("submit") >> job
    sched >> note() >> job
    lake >> data() >> fs >> data("point-in-time\ntraining set") >> job
    job >> data("model.tar.gz") >> reg >> build("approved version") >> ep
    reg >> build() >> bt
    users >> req() >> api >> req() >> fn >> req() >> ep
    fs >> req() >> fn
    [ep, bt] >> note() >> cw
