import azure.functions as fn
from server import app as flask, store
from collection import publish

app = fn.FunctionApp()
handler = fn.WsgiMiddleware(flask.wsgi_app)


@app.function_name(name="CadenceWeb")
@app.route(route="{*resource}", methods=["GET", "HEAD", "POST"],
           auth_level=fn.AuthLevel.ANONYMOUS)
def browser(req: fn.HttpRequest, context: fn.Context) -> fn.HttpResponse:
    return handler.handle(req, context)


@app.function_name(name="RefreshCollection")
@app.timer_trigger(arg_name="event", schedule="%CADENCE_CRON%",
                   run_on_startup=False, use_monitor=True)
def refresh(event: fn.TimerRequest):
    publish(store())
