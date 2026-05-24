import math
import logging
import arcade
import pymunk

from game_object import Beam, Bird, BlueBird, Column, Pig, YellowBird
from game_logic import get_impulse_vector, Point2D, get_distance

logging.basicConfig(level=logging.INFO)
logging.getLogger("arcade").setLevel(logging.WARNING)
logging.getLogger("pymunk").setLevel(logging.WARNING)
logging.getLogger("PIL").setLevel(logging.WARNING)

WIDTH = 1800
HEIGHT = 800
TITLE = "Angry birds"
GRAVITY = -900
SLINGSHOT_X = 150
SLINGSHOT_Y = 150
SLINGSHOT_START_RADIUS = 80
MAX_DRAG_DISTANCE = 120
MIN_DRAG_DISTANCE = 10
ABILITY_MIN_SPEED = 50
BIRD_SETTLE_SPEED = 30
BIRD_SETTLE_TIME = 1.5
BIRD_MAX_LIFETIME = 12.0


class App(arcade.View):
    def __init__(self):
        super().__init__()
        self.background = arcade.load_texture("assets/img/background3.png")
        self._sling_texture = arcade.load_texture("assets/img/sling-3.png")
        self.space = pymunk.Space()
        self.space.gravity = (0, GRAVITY)

        floor_body = pymunk.Body(body_type=pymunk.Body.STATIC)
        floor_shape = pymunk.Segment(floor_body, [0, 15], [WIDTH, 15], 0.0)
        floor_shape.friction = 10
        self.space.add(floor_body, floor_shape)

        self.sprites = arcade.SpriteList()
        self.birds = arcade.SpriteList()
        self.world = arcade.SpriteList()
        self.bird_queue = [YellowBird, BlueBird, Bird, YellowBird, BlueBird, Bird, Bird, Bird]
        self.queue_index = 0
        self.active_bird = None
        self.score = 0
        self.level = 1
        self.level_thresholds = {1: 300, 2: 700, 3: 1200}
        self.start_point = Point2D(SLINGSHOT_X, SLINGSHOT_Y)
        self.end_point = Point2D(SLINGSHOT_X, SLINGSHOT_Y)
        self.draw_line = False

        self.score_text = arcade.Text("", 20, HEIGHT - 40, arcade.color.WHITE, 22, bold=True)
        self.next_text = arcade.Text("", 20, HEIGHT - 70, arcade.color.YELLOW, 18)
        self.update_hud()

        self.add_columns()
        self.add_beams()
        self.add_pigs()

        self.handler = self.space.add_default_collision_handler()
        self.handler.post_solve = self.collision_handler

    def update_hud(self):
        next_type = self.bird_queue[self.queue_index % len(self.bird_queue)]
        self.score_text.text = f"Score: {self.score}   Level: {self.level}"
        self.next_text.text = f"Next: {next_type.__name__}"

    def clamp_drag_point(self, x: float, y: float) -> Point2D:
        raw_point = Point2D(x, y)
        origin = Point2D(SLINGSHOT_X, SLINGSHOT_Y)
        distance = get_distance(origin, raw_point)
        if distance <= MAX_DRAG_DISTANCE or distance == 0:
            return raw_point
        dx = raw_point.x - origin.x
        dy = raw_point.y - origin.y
        ratio = MAX_DRAG_DISTANCE / distance
        return Point2D(origin.x + dx * ratio, origin.y + dy * ratio)

    def is_in_slingshot_zone(self, x: float, y: float) -> bool:
        return get_distance(Point2D(SLINGSHOT_X, SLINGSHOT_Y), Point2D(x, y)) <= SLINGSHOT_START_RADIUS

    def get_bird_speed(self, bird) -> float:
        if bird is None:
            return 0
        vx, vy = bird.body.velocity
        return math.sqrt(vx * vx + vy * vy)

    def bird_out_of_bounds(self, bird) -> bool:
        return (
            bird.center_x < -200
            or bird.center_x > WIDTH + 200
            or bird.center_y < -200
            or bird.center_y > HEIGHT + 200
        )

    def initialize_bird_state(self, bird):
        bird.time_alive = 0.0
        bird.rest_time = 0.0

    def remove_bird(self, bird):
        if bird is self.active_bird:
            self.active_bird = None
        if bird in self.sprites:
            self.sprites.remove(bird)
        if bird in self.birds:
            self.birds.remove(bird)
        if bird.shape in self.space.shapes:
            self.space.remove(bird.shape, bird.body)

    def can_activate_ability(self) -> bool:
        if self.active_bird is None:
            return False
        if self.active_bird.shape not in self.space.shapes:
            self.active_bird = None
            return False
        if getattr(self.active_bird, "ability_used", True):
            return False
        return self.get_bird_speed(self.active_bird) > ABILITY_MIN_SPEED

    def spawn_next_bird(self, impulse_vector):
        bird_class = self.bird_queue[self.queue_index % len(self.bird_queue)]
        self.queue_index += 1
        if bird_class is YellowBird:
            bird = YellowBird(impulse_vector, SLINGSHOT_X, SLINGSHOT_Y, self.space)
        elif bird_class is BlueBird:
            bird = BlueBird(impulse_vector, SLINGSHOT_X, SLINGSHOT_Y, self.space)
        else:
            bird = Bird("assets/img/red-bird3.png", impulse_vector, SLINGSHOT_X, SLINGSHOT_Y, self.space)
        self.sprites.append(bird)
        self.birds.append(bird)
        self.initialize_bird_state(bird)
        self.active_bird = bird
        self.update_hud()

    def collision_handler(self, arbiter, space, data):
        impulse_norm = arbiter.total_impulse.length
        if impulse_norm < 100:
            return True
        if impulse_norm > 1200:
            for obj in self.world:
                if obj.shape in arbiter.shapes:
                    if isinstance(obj, Pig):
                        self.score += 200
                    else:
                        self.score += 100
                    obj.remove_from_sprite_lists()
                    self.space.remove(obj.shape, obj.body)
                    self.update_hud()
                    break
        return True

    def add_columns(self):
        for x in range(WIDTH // 2, WIDTH, 400):
            column = Column(x, 50, self.space)
            self.sprites.append(column)
            self.world.append(column)

    def add_beams(self):
        for x in range(WIDTH // 2 + 50, WIDTH, 400):
            beam = Beam(x, 160, self.space)
            self.sprites.append(beam)
            self.world.append(beam)

    def add_pigs(self):
        pig1 = Pig(WIDTH / 2, 100, self.space)
        self.sprites.append(pig1)
        self.world.append(pig1)

    def on_update(self, delta_time: float):
        self.space.step(1 / 60.0)
        self.sprites.update(delta_time)
        for bird in list(self.birds):
            if bird.shape not in self.space.shapes:
                self.remove_bird(bird)
                continue
            bird.time_alive = getattr(bird, "time_alive", 0.0) + delta_time
            speed = self.get_bird_speed(bird)
            if speed < BIRD_SETTLE_SPEED:
                bird.rest_time = getattr(bird, "rest_time", 0.0) + delta_time
            else:
                bird.rest_time = 0.0
            if (
                self.bird_out_of_bounds(bird)
                or bird.rest_time >= BIRD_SETTLE_TIME
                or bird.time_alive >= BIRD_MAX_LIFETIME
            ):
                self.remove_bird(bird)
        threshold = self.level_thresholds.get(self.level)
        if threshold and self.score >= threshold:
            self.level += 1
            self.load_level(self.level)
            self.update_hud()

    def on_mouse_press(self, x, y, button, modifiers):
        if button != arcade.MOUSE_BUTTON_LEFT:
            return
        if self.can_activate_ability():
            if isinstance(self.active_bird, YellowBird):
                self.active_bird.activate_ability()
                return
            if isinstance(self.active_bird, BlueBird):
                new_birds = self.active_bird.activate_ability(self.space, self.sprites, self.birds)
                original_bird = self.active_bird
                self.remove_bird(original_bird)
                for new_bird in new_birds:
                    self.initialize_bird_state(new_bird)
                self.active_bird = new_birds[1] if len(new_birds) > 1 else (new_birds[0] if new_birds else None)
                return
        if self.active_bird is not None:
            return
        if not self.is_in_slingshot_zone(x, y):
            return
        self.start_point = Point2D(SLINGSHOT_X, SLINGSHOT_Y)
        self.end_point = Point2D(SLINGSHOT_X, SLINGSHOT_Y)
        self.draw_line = True

    def on_mouse_drag(self, x: int, y: int, dx: int, dy: int, buttons: int, modifiers: int):
        if buttons == arcade.MOUSE_BUTTON_LEFT and self.draw_line:
            self.end_point = self.clamp_drag_point(x, y)

    def on_mouse_release(self, x: int, y: int, button: int, modifiers: int):
        if button != arcade.MOUSE_BUTTON_LEFT or not self.draw_line:
            return
        self.end_point = self.clamp_drag_point(x, y)
        self.draw_line = False
        if get_distance(self.start_point, self.end_point) < MIN_DRAG_DISTANCE:
            self.end_point = Point2D(SLINGSHOT_X, SLINGSHOT_Y)
            return
        impulse_vector = get_impulse_vector(self.start_point, self.end_point)
        self.spawn_next_bird(impulse_vector)
        self.end_point = Point2D(SLINGSHOT_X, SLINGSHOT_Y)

    def on_draw(self):
        self.clear()
        arcade.draw_texture_rect(self.background, arcade.LRBT(0, WIDTH, 0, HEIGHT))
        arcade.draw_texture_rect(self._sling_texture, arcade.LRBT(100, 200, 15, 180))
        self.sprites.draw()
        self.score_text.draw()
        self.next_text.draw()
        if self.draw_line:
            arcade.draw_line(
                self.start_point.x,
                self.start_point.y,
                self.end_point.x,
                self.end_point.y,
                arcade.color.BLACK,
                3,
            )

    def load_level(self, level):
        for bird in list(self.birds):
            self.remove_bird(bird)
        self.active_bird = None
        for obj in list(self.world):
            if obj.shape in self.space.shapes:
                self.space.remove(obj.shape, obj.body)
            obj.remove_from_sprite_lists()
        self.world = arcade.SpriteList()

        num_pigs = level + 1
        num_columns = level + 2
        for i in range(num_pigs):
            pig = Pig(WIDTH // 2 + i * 180, 100, self.space)
            self.sprites.append(pig)
            self.world.append(pig)
        for i in range(num_columns):
            col = Column(WIDTH // 2 + i * 250, 50, self.space)
            self.sprites.append(col)
            self.world.append(col)
        self.add_beams()


def main():
    window = arcade.Window(WIDTH, HEIGHT, TITLE)
    game = App()
    window.show_view(game)
    arcade.run()


if __name__ == "__main__":
    main()
